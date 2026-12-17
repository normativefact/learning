#!/usr/bin/env python3
"""Background Postgres FIRe-on-FSRS scheduler for relational (concept, rung) checks.

Connects strictly as the least-privilege ``study_scheduler`` role (never
superuser, never touches ``item_keys``). Incrementally folds ``grade`` events
from ``study_events`` (excluding ``atomic`` Anki items) into ``review_state``
using FSRS-6 tuned for relational concepts (lower desired retention 0.75,
higher initial stability) augmented with Fractional Implicit Repetition (FIRe):

- Passing a higher-level node P (Good/Easy) propagates fractional stability
  credit down the encompassing graph (``encompasses``/``requires`` edges and
  lower rungs of the same concept) via:
      S_new = S_old + w * (S_full - S_old)
  guarded by R_C < 0.92 so repeated same-day practice never inflates stability.
- Failing a higher-level node P (Again) triggers knockback: ``subsumed``
  encompassed children are reopened to ``active`` and pulled forward if stale.
- Nodes covered by mastered higher rungs or mastered encompassing parents
  (sum(w) >= 1.0) are automatically marked ``subsumed`` and hidden from the
  explicit queue; finished goals can be frozen as ``dormant`` while FSRS
  passively tracks their estimated retrievability.
- Due reviews are top-down batched (repetition compression): active nodes that
  encompass the most due children and have the lowest retrievability come first.
"""

from __future__ import annotations

import argparse
import heapq
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

import fsrs
from fsrs.scheduler import DEFAULT_PARAMETERS as FSRS_DEFAULT_PARAMETERS
import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

SCHEDULER_ROLE = "study_scheduler"

# Relational (non-atomic) Postgres defaults vs. Anki's 0.85-0.90 atomic retention.
DEFAULT_RELATIONAL_RETENTION = 0.75
RELATIONAL_INIT_STABILITY_SCALE = 1.5

# FIRe parameters.
FIRE_RETRIEVABILITY_CAP = 0.92
FIRE_MIN_WEIGHT = 0.05
FIRE_MAX_DEPTH = 4
FIRE_DEFAULT_ENCOMPASSES_WEIGHT = 0.5
FIRE_DEFAULT_REQUIRES_WEIGHT = 0.3
FIRE_SAME_CONCEPT_LOWER_RUNG_WEIGHT = 1.0
SUBSUMPTION_WEIGHT_THRESHOLD = 1.0
KNOCKBACK_MIN_WEIGHT = 0.25
MASTERED_MIN_STABILITY = 2.0

VALID_LIFECYCLE_STATES = ("active", "subsumed", "dormant")

RELATIONAL_FSRS_PARAMETERS: tuple[float, ...] = tuple(
    p * RELATIONAL_INIT_STABILITY_SCALE if idx < 4 else p
    for idx, p in enumerate(FSRS_DEFAULT_PARAMETERS)
)

UNPROCESSED_GRADES_SQL = """
SELECT
    e.id,
    e.occurred_at,
    COALESCE(att.attempt_at, e.occurred_at) AS review_at,
    e.concept_id,
    e.rung,
    e.score,
    e.verdict,
    e.status_band,
    c.domain
FROM study_events e
JOIN concepts c ON c.id = e.concept_id
LEFT JOIN items i ON i.id = e.item_id
LEFT JOIN LATERAL (
    SELECT a.occurred_at AS attempt_at
    FROM study_events a
    WHERE a.event_type = 'attempt'
      AND a.item_id = e.item_id
      AND a.occurred_at <= e.occurred_at
    ORDER BY a.occurred_at DESC, a.id DESC
    LIMIT 1
) att ON e.item_id IS NOT NULL
LEFT JOIN review_state rs
  ON rs.concept_id = e.concept_id
 AND rs.rung = e.rung
WHERE e.event_type = 'grade'
  AND e.concept_id IS NOT NULL
  AND e.rung IS NOT NULL
  AND c.status <> 'retired'
  AND (i.atomicity IS NULL OR i.atomicity = 'non_atomic')
  AND (i.kind IS NULL OR i.kind <> 'pre-check')
  AND (rs.last_event_id IS NULL OR e.id > rs.last_event_id)
  AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
ORDER BY COALESCE(att.attempt_at, e.occurred_at) ASC, e.id ASC
"""

ENCOMPASSING_EDGES_SQL = """
SELECT
    e.from_concept_id,
    e.from_rung,
    e.to_concept_id,
    e.to_rung,
    e.kind,
    e.weight
FROM edges e
JOIN concepts cf ON cf.id = e.from_concept_id
JOIN concepts ct ON ct.id = e.to_concept_id
WHERE e.kind IN ('encompasses', 'requires')
  AND e.status <> 'retired'
  AND cf.status <> 'retired'
  AND ct.status <> 'retired'
"""

DUE_REVIEWS_SQL = """
SELECT
    rs.concept_id,
    c.title,
    c.domain,
    rs.rung,
    rs.state,
    rs.lifecycle_state,
    rs.stability,
    rs.difficulty,
    rs.reps,
    rs.lapses,
    rs.implicit_credit_count,
    rs.due_at,
    rs.last_review_at,
    rs.last_implicit_at,
    rs.fsrs_card,
    COALESCE((
        SELECT COUNT(DISTINCT (child_rs.concept_id, child_rs.rung))
        FROM review_state child_rs
        JOIN concepts cc ON cc.id = child_rs.concept_id
        WHERE cc.status <> 'retired'
          AND child_rs.lifecycle_state = 'active'
          AND child_rs.due_at <= %(as_of)s
          AND (
              (
                  child_rs.concept_id = rs.concept_id
                  AND child_rs.rung < rs.rung
              )
              OR EXISTS (
                  SELECT 1
                  FROM edges e
                  WHERE e.from_concept_id = rs.concept_id
                    AND e.to_concept_id = child_rs.concept_id
                    AND e.kind IN ('encompasses', 'requires')
                    AND e.status <> 'retired'
                    AND (e.from_rung IS NULL OR e.from_rung <= rs.rung)
                    AND (e.to_rung IS NULL OR e.to_rung = child_rs.rung)
              )
          )
    ), 0) AS encompassed_due_count
FROM review_state rs
JOIN concepts c ON c.id = rs.concept_id
WHERE c.status <> 'retired'
  AND rs.lifecycle_state = 'active'
  AND rs.due_at <= %(as_of)s
  AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
ORDER BY encompassed_due_count DESC, rs.due_at ASC, rs.concept_id ASC, rs.rung ASC
LIMIT %(limit)s
"""


def make_relational_scheduler(
    *, desired_retention: float = DEFAULT_RELATIONAL_RETENTION
) -> fsrs.Scheduler:
    """Build an FSRS-6 scheduler tuned for relational concepts."""
    if not (0.50 < desired_retention < 0.99):
        raise ValueError(f"desired_retention must be in (0.50, 0.99), got {desired_retention}")
    return fsrs.Scheduler(
        parameters=RELATIONAL_FSRS_PARAMETERS,
        desired_retention=desired_retention,
        enable_fuzzing=False,
    )


def connect_scheduler(db: str = "study_dev", url: str | None = None) -> psycopg.Connection:
    """Open a direct Postgres connection as ``study_scheduler``."""
    base = url or f"postgresql://{SCHEDULER_ROLE}@127.0.0.1:5432/{db}"
    conninfo = make_conninfo(base, user=SCHEDULER_ROLE)
    return psycopg.connect(conninfo, row_factory=dict_row)


def grade_to_rating(
    *,
    score: float | None = None,
    status_band: str | None = None,
    verdict: str | None = None,
) -> fsrs.Rating:
    """Map a study_events grade row to an FSRS Rating."""
    if score is not None:
        if score < 0.50:
            return fsrs.Rating.Again
        if score < 0.85:
            return fsrs.Rating.Hard
        if score < 0.98:
            return fsrs.Rating.Good
        return fsrs.Rating.Easy

    if status_band == "red" or verdict in ("incorrect", "empty", "not_demonstrated"):
        return fsrs.Rating.Again
    if status_band == "orange" or verdict == "partial":
        return fsrs.Rating.Hard
    if status_band == "green" or verdict == "correct":
        return fsrs.Rating.Good
    return fsrs.Rating.Hard


def _parse_as_of(value: str | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _edge_weight(kind: str, weight: float | None) -> float:
    if weight is not None:
        return max(0.0, min(1.0, float(weight)))
    if kind == "encompasses":
        return FIRE_DEFAULT_ENCOMPASSES_WEIGHT
    return FIRE_DEFAULT_REQUIRES_WEIGHT


def _load_encompassing_edges(conn: psycopg.Connection) -> dict[str, list[dict[str, Any]]]:
    """Load outgoing encompassing/prerequisite edges grouped by from_concept_id."""
    adj: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in conn.execute(ENCOMPASSING_EDGES_SQL).fetchall():
        w = _edge_weight(row["kind"], row["weight"])
        if w <= 0.0:
            continue
        adj[row["from_concept_id"]].append(
            {
                "from_rung": row["from_rung"],
                "to_concept_id": row["to_concept_id"],
                "to_rung": row["to_rung"],
                "kind": row["kind"],
                "weight": w,
            }
        )
    return adj


def find_encompassed_targets(
    parent_key: tuple[str, int],
    *,
    adj: dict[str, list[dict[str, Any]]],
    tracked_rungs_by_concept: dict[str, set[int]],
    min_weight: float = FIRE_MIN_WEIGHT,
    max_depth: int = FIRE_MAX_DEPTH,
) -> dict[tuple[str, int], float]:
    """Cycle-safe transitive walk returning {child_key: max_effective_weight}."""
    best: dict[tuple[str, int], float] = {}
    # Max-heap using negative weight so strongest paths settle first.
    heap: list[tuple[float, int, str, int]] = [(-1.0, 0, parent_key[0], parent_key[1])]

    while heap:
        neg_w, depth, cid, rung = heapq.heappop(heap)
        curr_w = -neg_w
        if depth >= max_depth:
            continue

        neighbors: list[tuple[tuple[str, int], float]] = []

        # 1. Same-concept lower rung: passing (C, r) encompasses (C, r - 1) at w=1.0.
        if rung > 0:
            lower_key = (cid, rung - 1)
            neighbors.append((lower_key, FIRE_SAME_CONCEPT_LOWER_RUNG_WEIGHT))

        # 2. Graph edges: encompasses / requires.
        for edge in adj.get(cid, ()):
            if edge["from_rung"] is not None and rung < int(edge["from_rung"]):
                continue
            target_cid = edge["to_concept_id"]
            if edge["to_rung"] is not None:
                target_rungs = [int(edge["to_rung"])]
            else:
                target_rungs = [
                    r for r in tracked_rungs_by_concept.get(target_cid, ()) if r <= rung
                ]
            for tr in target_rungs:
                neighbors.append(((target_cid, tr), edge["weight"]))

        for next_key, edge_w in neighbors:
            if next_key == parent_key:
                continue
            next_w = min(1.0, curr_w * edge_w)
            if next_w < min_weight:
                continue
            if next_w > best.get(next_key, 0.0) + 1e-9:
                best[next_key] = next_w
                heapq.heappush(heap, (-next_w, depth + 1, next_key[0], next_key[1]))

    return best


def apply_fire_credit(
    card: fsrs.Card,
    *,
    weight: float,
    review_dt: datetime,
    scheduler: fsrs.Scheduler,
    retrievability_cap: float = FIRE_RETRIEVABILITY_CAP,
) -> tuple[fsrs.Card, dict[str, Any]] | None:
    """Apply FIRe fractional stability bump to an encompassed child card.

    Computes S_full (stability if graded Good today at current R_C), guards
    against over-crediting when R_C >= retrievability_cap, and updates:
        S_new = S_old + w * (S_full - S_old)
    recomputing due_at via the FSRS forgetting curve at desired_retention.
    """
    if card.stability is None or card.last_review is None:
        return None
    if weight <= 0.0:
        return None

    r_c = float(scheduler.get_card_retrievability(card, current_datetime=review_dt))
    if r_c >= retrievability_cap:
        return None

    probe_card = fsrs.Card.from_dict(card.to_dict())
    full_card, _ = scheduler.review_card(probe_card, fsrs.Rating.Good, review_dt)
    s_old = float(card.stability)
    s_full = float(full_card.stability) if full_card.stability is not None else s_old
    if s_full <= s_old:
        return None

    w = min(1.0, float(weight))
    s_new = s_old + w * (s_full - s_old)
    interval_days = scheduler._next_interval(stability=s_new)

    updated = fsrs.Card.from_dict(card.to_dict())
    updated.stability = s_new
    updated.last_review = review_dt
    updated.due = review_dt + timedelta(days=interval_days)
    if full_card.state == fsrs.State.Review and w >= 0.5:
        updated.state = fsrs.State.Review
        updated.step = None

    return updated, {
        "weight": round(w, 4),
        "retrievability": round(r_c, 4),
        "s_old": round(s_old, 4),
        "s_full": round(s_full, 4),
        "s_new": round(s_new, 4),
        "interval_days": interval_days,
        "due_at": updated.due.isoformat(),
    }


def _is_mastered(entry: dict[str, Any]) -> bool:
    """Return True if a review_state entry is mastered enough to subsume children."""
    if entry["lifecycle_state"] == "dormant":
        return False
    card: fsrs.Card = entry["card"]
    if card.state != fsrs.State.Review:
        return False
    if card.stability is None or float(card.stability) < MASTERED_MIN_STABILITY:
        return False
    return int(entry["reps"]) >= 1


def _load_all_review_state(conn: psycopg.Connection) -> dict[tuple[str, int], dict[str, Any]]:
    rows = conn.execute("SELECT * FROM review_state").fetchall()
    cache: dict[tuple[str, int], dict[str, Any]] = {}
    for row in rows:
        key = (row["concept_id"], int(row["rung"]))
        cache[key] = {
            "card": fsrs.Card.from_dict(row["fsrs_card"]),
            "reps": int(row["reps"]),
            "lapses": int(row["lapses"]),
            "lifecycle_state": row["lifecycle_state"],
            "implicit_credit_count": int(row["implicit_credit_count"]),
            "last_implicit_at": row["last_implicit_at"],
            "last_event_id": row["last_event_id"],
            "dirty": False,
        }
    return cache


def _upsert_entry(
    conn: psycopg.Connection, key: tuple[str, int], entry: dict[str, Any]
) -> None:
    card: fsrs.Card = entry["card"]
    card_dict = card.to_dict()
    state_name = card.state.name.lower()
    conn.execute(
        """
        INSERT INTO review_state (
            concept_id, rung, stability, difficulty, due_at,
            last_review_at, reps, lapses, state, lifecycle_state,
            implicit_credit_count, last_implicit_at, last_event_id, fsrs_card
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        ON CONFLICT (concept_id, rung) DO UPDATE SET
            stability = EXCLUDED.stability,
            difficulty = EXCLUDED.difficulty,
            due_at = EXCLUDED.due_at,
            last_review_at = EXCLUDED.last_review_at,
            reps = EXCLUDED.reps,
            lapses = EXCLUDED.lapses,
            state = EXCLUDED.state,
            lifecycle_state = EXCLUDED.lifecycle_state,
            implicit_credit_count = EXCLUDED.implicit_credit_count,
            last_implicit_at = EXCLUDED.last_implicit_at,
            last_event_id = EXCLUDED.last_event_id,
            fsrs_card = EXCLUDED.fsrs_card
        """,
        (
            key[0],
            key[1],
            card.stability,
            card.difficulty,
            card.due,
            card.last_review,
            entry["reps"],
            entry["lapses"],
            state_name,
            entry["lifecycle_state"],
            entry["implicit_credit_count"],
            entry["last_implicit_at"],
            entry["last_event_id"],
            json.dumps(card_dict),
        ),
    )


def sync_reviews(
    conn: psycopg.Connection,
    *,
    domain: str | None = None,
    desired_retention: float = DEFAULT_RELATIONAL_RETENTION,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fold unprocessed non-atomic grade events into review_state with FIRe."""
    scheduler = make_relational_scheduler(desired_retention=desired_retention)
    events = conn.execute(UNPROCESSED_GRADES_SQL, {"domain": domain}).fetchall()
    adj = _load_encompassing_edges(conn)
    state_cache = _load_all_review_state(conn)

    tracked_rungs_by_concept: dict[str, set[int]] = defaultdict(set)
    for cid, rung in state_cache:
        tracked_rungs_by_concept[cid].add(rung)

    updates: list[dict[str, Any]] = []
    fire_credits: list[dict[str, Any]] = []
    knockbacks: list[dict[str, Any]] = []

    for ev in events:
        key = (ev["concept_id"], int(ev["rung"]))
        if key not in state_cache:
            state_cache[key] = {
                "card": fsrs.Card(),
                "reps": 0,
                "lapses": 0,
                "lifecycle_state": "active",
                "implicit_credit_count": 0,
                "last_implicit_at": None,
                "last_event_id": None,
                "dirty": False,
            }
            tracked_rungs_by_concept[key[0]].add(key[1])

        entry = state_cache[key]
        card = entry["card"]
        rating = grade_to_rating(
            score=ev["score"],
            status_band=ev["status_band"],
            verdict=ev["verdict"],
        )
        review_dt: datetime = ev["review_at"]
        if review_dt.tzinfo is None:
            review_dt = review_dt.replace(tzinfo=timezone.utc)

        prev_state = card.state
        updated_card, _review_log = scheduler.review_card(card, rating, review_dt)
        entry["card"] = updated_card
        entry["reps"] += 1
        entry["last_event_id"] = ev["id"]
        entry["dirty"] = True
        if rating == fsrs.Rating.Again and (prev_state == fsrs.State.Review or entry["reps"] > 1):
            entry["lapses"] += 1
        # Explicit review on a subsumed node reactivates it if failed.
        if rating == fsrs.Rating.Again and entry["lifecycle_state"] == "subsumed":
            entry["lifecycle_state"] = "active"

        targets = find_encompassed_targets(
            key,
            adj=adj,
            tracked_rungs_by_concept=tracked_rungs_by_concept,
        )

        # FIRe credit propagation on pass (Good / Easy).
        if rating in (fsrs.Rating.Good, fsrs.Rating.Easy):
            for child_key, weight in targets.items():
                child_entry = state_cache.get(child_key)
                if child_entry is None or child_entry["lifecycle_state"] == "dormant":
                    continue
                credited = apply_fire_credit(
                    child_entry["card"],
                    weight=weight,
                    review_dt=review_dt,
                    scheduler=scheduler,
                )
                if credited is None:
                    continue
                new_child_card, credit_meta = credited
                child_entry["card"] = new_child_card
                child_entry["implicit_credit_count"] += 1
                child_entry["last_implicit_at"] = review_dt
                child_entry["dirty"] = True
                fire_credits.append(
                    {
                        "source_event_id": ev["id"],
                        "parent_concept_id": key[0],
                        "parent_rung": key[1],
                        "child_concept_id": child_key[0],
                        "child_rung": child_key[1],
                        **credit_meta,
                    }
                )

        # FIRe failure knockback on fail (Again): reopen subsumed children.
        elif rating == fsrs.Rating.Again:
            for child_key, weight in targets.items():
                if weight < KNOCKBACK_MIN_WEIGHT:
                    continue
                child_entry = state_cache.get(child_key)
                if child_entry is None or child_entry["lifecycle_state"] != "subsumed":
                    continue
                child_entry["lifecycle_state"] = "active"
                child_card: fsrs.Card = child_entry["card"]
                r_c = (
                    float(scheduler.get_card_retrievability(child_card, current_datetime=review_dt))
                    if child_card.stability is not None and child_card.last_review is not None
                    else 0.0
                )
                if r_c < 0.90 and child_card.due > review_dt:
                    child_card.due = review_dt
                child_entry["dirty"] = True
                knockbacks.append(
                    {
                        "source_event_id": ev["id"],
                        "parent_concept_id": key[0],
                        "parent_rung": key[1],
                        "reopened_concept_id": child_key[0],
                        "reopened_rung": child_key[1],
                        "weight": round(weight, 4),
                        "due_at": child_card.due.isoformat(),
                    }
                )

        updates.append(
            {
                "event_id": ev["id"],
                "concept_id": key[0],
                "rung": key[1],
                "rating": rating.name,
                "state": updated_card.state.name.lower(),
                "lifecycle_state": entry["lifecycle_state"],
                "stability": updated_card.stability,
                "difficulty": updated_card.difficulty,
                "due_at": updated_card.due.isoformat(),
                "reps": entry["reps"],
                "lapses": entry["lapses"],
            }
        )

    # Recompute automatic subsumption across tracked non-dormant nodes whenever
    # at least one grade event was processed.
    subsumed_transitions: list[dict[str, Any]] = []
    if events:
        mastered_keys = [k for k, v in state_cache.items() if _is_mastered(v)]
        coverage_weights: dict[tuple[str, int], float] = defaultdict(float)
        for m_key in mastered_keys:
            for child_key, w in find_encompassed_targets(
                m_key,
                adj=adj,
                tracked_rungs_by_concept=tracked_rungs_by_concept,
            ).items():
                coverage_weights[child_key] += w

        for node_key, entry in state_cache.items():
            if entry["lifecycle_state"] == "dormant":
                continue
            total_w = coverage_weights.get(node_key, 0.0)
            if total_w >= SUBSUMPTION_WEIGHT_THRESHOLD and entry["lifecycle_state"] == "active":
                entry["lifecycle_state"] = "subsumed"
                entry["dirty"] = True
                subsumed_transitions.append(
                    {
                        "concept_id": node_key[0],
                        "rung": node_key[1],
                        "lifecycle_state": "subsumed",
                        "encompassing_weight_sum": round(total_w, 4),
                    }
                )

    dirty_count = 0
    if not dry_run:
        for node_key, entry in state_cache.items():
            if entry["dirty"]:
                _upsert_entry(conn, node_key, entry)
                dirty_count += 1
        conn.commit()
    else:
        dirty_count = sum(1 for entry in state_cache.values() if entry["dirty"])

    return {
        "processed_events": len(updates),
        "updated_rungs": dirty_count,
        "desired_retention": desired_retention,
        "dry_run": dry_run,
        "updates": updates,
        "fire_credits": fire_credits,
        "knockbacks": knockbacks,
        "subsumed_transitions": subsumed_transitions,
    }


def set_lifecycle_state(
    conn: psycopg.Connection,
    *,
    state: str,
    concept_id: str | None = None,
    rung: int | None = None,
    domain: str | None = None,
) -> dict[str, Any]:
    """Explicitly set lifecycle_state ('active', 'subsumed', 'dormant') for a node or domain."""
    if state not in VALID_LIFECYCLE_STATES:
        raise ValueError(f"invalid lifecycle_state {state!r}; expected one of {VALID_LIFECYCLE_STATES}")
    if concept_id is None and domain is None:
        raise ValueError("specify --concept (with optional --rung) or --domain")

    if concept_id is not None:
        if rung is not None:
            rows = conn.execute(
                """
                UPDATE review_state
                SET lifecycle_state = %s
                WHERE concept_id = %s AND rung = %s
                RETURNING concept_id, rung, lifecycle_state
                """,
                (state, concept_id, rung),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                UPDATE review_state
                SET lifecycle_state = %s
                WHERE concept_id = %s
                RETURNING concept_id, rung, lifecycle_state
                """,
                (state, concept_id),
            ).fetchall()
    else:
        rows = conn.execute(
            """
            UPDATE review_state rs
            SET lifecycle_state = %s
            FROM concepts c
            WHERE c.id = rs.concept_id
              AND c.domain = %s
            RETURNING rs.concept_id, rs.rung, rs.lifecycle_state
            """,
            (state, domain),
        ).fetchall()

    conn.commit()
    return {"updated": len(rows), "lifecycle_state": state, "rows": rows}


def list_status(
    conn: psycopg.Connection,
    *,
    domain: str | None = None,
    lifecycle_state: str | None = None,
    desired_retention: float = DEFAULT_RELATIONAL_RETENTION,
    as_of: datetime | None = None,
) -> list[dict[str, Any]]:
    """List review_state rows (including dormant/subsumed) with passive FSRS retrievability."""
    now = as_of or datetime.now(timezone.utc)
    scheduler = make_relational_scheduler(desired_retention=desired_retention)
    rows = conn.execute(
        """
        SELECT rs.*, c.title, c.domain
        FROM review_state rs
        JOIN concepts c ON c.id = rs.concept_id
        WHERE c.status <> 'retired'
          AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
          AND (%(lifecycle_state)s::text IS NULL OR rs.lifecycle_state = %(lifecycle_state)s)
        ORDER BY rs.lifecycle_state ASC, rs.due_at ASC, rs.concept_id ASC, rs.rung ASC
        """,
        {"domain": domain, "lifecycle_state": lifecycle_state},
    ).fetchall()

    out = []
    for row in rows:
        card = fsrs.Card.from_dict(row["fsrs_card"])
        ret = scheduler.get_card_retrievability(card, current_datetime=now)
        out.append(
            {
                "concept_id": row["concept_id"],
                "title": row["title"],
                "domain": row["domain"],
                "rung": row["rung"],
                "state": row["state"],
                "lifecycle_state": row["lifecycle_state"],
                "stability": row["stability"],
                "difficulty": row["difficulty"],
                "retrievability": round(float(ret), 4),
                "reps": row["reps"],
                "lapses": row["lapses"],
                "implicit_credit_count": row["implicit_credit_count"],
                "due_at": row["due_at"],
                "last_review_at": row["last_review_at"],
                "last_implicit_at": row["last_implicit_at"],
                "last_event_id": row["last_event_id"],
            }
        )
    return out


def list_due(
    conn: psycopg.Connection,
    *,
    domain: str | None = None,
    limit: int = 10,
    desired_retention: float = DEFAULT_RELATIONAL_RETENTION,
    as_of: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return overdue active (concept, rung) reviews ordered top-down (compression) then lowest R."""
    now = as_of or datetime.now(timezone.utc)
    scheduler = make_relational_scheduler(desired_retention=desired_retention)
    rows = conn.execute(
        DUE_REVIEWS_SQL,
        {"domain": domain, "as_of": now, "limit": limit},
    ).fetchall()
    out = []
    for row in rows:
        card = fsrs.Card.from_dict(row["fsrs_card"])
        ret = scheduler.get_card_retrievability(card, current_datetime=now)
        out.append(
            {
                "concept_id": row["concept_id"],
                "title": row["title"],
                "domain": row["domain"],
                "rung": row["rung"],
                "state": row["state"],
                "lifecycle_state": row["lifecycle_state"],
                "stability": row["stability"],
                "difficulty": row["difficulty"],
                "retrievability": round(float(ret), 4),
                "reps": row["reps"],
                "lapses": row["lapses"],
                "implicit_credit_count": row["implicit_credit_count"],
                "due_at": row["due_at"],
                "last_review_at": row["last_review_at"],
                "encompassed_due_count": row["encompassed_due_count"],
            }
        )
    out.sort(key=lambda r: (-int(r["encompassed_due_count"]), float(r["retrievability"]), r["due_at"]))
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Background Postgres FIRe-on-FSRS scheduler")
    parser.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    parser.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    parser.add_argument(
        "--desired-retention",
        type=float,
        default=DEFAULT_RELATIONAL_RETENTION,
        help=f"Relational target retention (default: {DEFAULT_RELATIONAL_RETENTION})",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync", help="Fold unprocessed non-atomic grade events with FIRe credit & subsumption")
    p_sync.add_argument("--domain")
    p_sync.add_argument("--dry-run", action="store_true")

    p_status = sub.add_parser("status", help="Show tracked review_state rows with passive retrievability")
    p_status.add_argument("--domain")
    p_status.add_argument("--lifecycle", choices=VALID_LIFECYCLE_STATES)
    p_status.add_argument("--as-of", help="ISO-8601 timestamp (default: now UTC)")

    p_due = sub.add_parser("due", help="List overdue active relational reviews (top-down batched)")
    p_due.add_argument("--domain")
    p_due.add_argument("--limit", type=int, default=10)
    p_due.add_argument("--as-of", help="ISO-8601 timestamp (default: now UTC)")

    p_life = sub.add_parser("set-lifecycle", help="Set lifecycle_state (active|subsumed|dormant) for a node or domain")
    p_life.add_argument("--state", required=True, choices=VALID_LIFECYCLE_STATES)
    p_life.add_argument("--concept", help="Concept ID to update")
    p_life.add_argument("--rung", type=int, choices=range(5), help="Optional rung (0..4) when --concept is set")
    p_life.add_argument("--domain", help="Domain to update (e.g. freeze a finished goal as dormant)")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with connect_scheduler(args.db, args.url) as conn:
            if args.command == "sync":
                result = sync_reviews(
                    conn,
                    domain=args.domain,
                    desired_retention=args.desired_retention,
                    dry_run=args.dry_run,
                )
            elif args.command == "status":
                result = list_status(
                    conn,
                    domain=args.domain,
                    lifecycle_state=args.lifecycle,
                    desired_retention=args.desired_retention,
                    as_of=_parse_as_of(args.as_of),
                )
            elif args.command == "due":
                result = list_due(
                    conn,
                    domain=args.domain,
                    limit=args.limit,
                    desired_retention=args.desired_retention,
                    as_of=_parse_as_of(args.as_of),
                )
            elif args.command == "set-lifecycle":
                result = set_lifecycle_state(
                    conn,
                    state=args.state,
                    concept_id=args.concept,
                    rung=args.rung,
                    domain=args.domain,
                )
            else:
                raise ValueError(f"unknown command: {args.command}")
        print(json.dumps(result, indent=2, default=str))
        return 0
    except (psycopg.Error, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
