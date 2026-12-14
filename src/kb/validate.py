"""Well-formedness of a knowledge map, checked mechanically on the finite case model.

Checks: prerequisite and unfolds_into graphs, notation agreement, partitions,
refinement between tiers, descent of preserves/omits (computed, not trusted),
and that every bridge witness really is a counterexample.

cf. model.py for the data, docs/KNOWLEDGE_DB.md for the rules in prose.
"""

from __future__ import annotations

from kb.model import Concept, KnowledgeMap, Tier
from kb.semantics import descending, failing_block, value_key


def validate_map(m: KnowledgeMap) -> list[str]:
    """Return a list of problems; empty means well-formed."""
    problems: list[str] = []
    problems += _graph_problems(m)
    problems += _notation_problems(m)
    for c in m.concepts.values():
        problems += _concept_problems(c)
    return problems


def _graph_problems(m: KnowledgeMap) -> list[str]:
    problems: list[str] = []
    for field in ("prereqs", "unfolds_into"):
        edges = {c.id: getattr(c, field) for c in m.concepts.values()}
        for cid, targets in edges.items():
            for t in targets:
                if t not in m.concepts:
                    problems.append(f"{cid}: unknown {field} target {t!r}")
        state: dict[str, int] = {}

        def visit(node: str, path: list[str]) -> None:
            if state.get(node) == 2 or node not in edges:
                return
            if state.get(node) == 1:
                problems.append(f"{field} cycle: " + " -> ".join(path + [node]))
                return
            state[node] = 1
            for t in edges[node]:
                visit(t, path + [node])
            state[node] = 2

        for cid in edges:
            visit(cid, [])
    return problems


def _notation_problems(m: KnowledgeMap) -> list[str]:
    problems: list[str] = []
    seen: dict[str, tuple[str, str]] = {}
    for c in m.concepts.values():
        for n in c.notation:
            if n.symbol in seen and seen[n.symbol][1] != n.meaning:
                other = seen[n.symbol][0]
                problems.append(
                    f"notation {n.symbol!r} means {n.meaning!r} in {c.id} "
                    f"but {seen[n.symbol][1]!r} in {other}"
                )
            seen.setdefault(n.symbol, (c.id, n.meaning))
    return problems


def _concept_problems(c: Concept) -> list[str]:
    problems: list[str] = []
    if not c.cases:
        problems.append(f"{c.id}: no cases")
    pids: list[str] = []
    for p in c.properties:
        if p.id in pids:
            problems.append(f"{c.id}: duplicate property id {p.id!r}")
        pids.append(p.id)
        missing = set(c.cases) - set(p.values)
        extra = set(p.values) - set(c.cases)
        if missing:
            problems.append(f"{c.id}.{p.id}: no value for cases {sorted(missing)}")
        if extra:
            problems.append(f"{c.id}.{p.id}: values for unknown cases {sorted(extra)}")
    if not c.tiers:
        problems.append(f"{c.id}: no tiers")
        return problems

    tiers = list(c.tiers)
    for i, tier in enumerate(tiers):
        problems += _partition_problems(c, i, tier)
    for k in range(1, len(tiers)):
        prev = tiers[k - 1]
        for block in tiers[k].blocks:
            if block and not any(block <= p for p in prev.blocks):
                problems.append(
                    f"{c.id}: tier {k} does not refine tier {k - 1}: "
                    f"block {sorted(block)} crosses earlier blocks"
                )
    for tier in tiers:
        problems += _declaration_problems(c, tier)
    if tiers[-1].omits:
        problems.append(f"{c.id}: finest tier {tiers[-1].level} still omits {list(tiers[-1].omits)}")
    for k, tier in enumerate(tiers):
        problems += _bridge_problems(c, tier, tiers[k + 1] if k + 1 < len(tiers) else None)
    return problems


def _partition_problems(c: Concept, i: int, tier: Tier) -> list[str]:
    problems: list[str] = []
    if tier.level != i:
        problems.append(f"{c.id}: tier at position {i} has level {tier.level} (expected {i})")
    where: dict[str, int] = {}
    for b, block in enumerate(tier.blocks):
        if not block:
            problems.append(f"{c.id}.tier{tier.level}: empty block")
        for case in block:
            if case not in c.cases:
                problems.append(f"{c.id}.tier{tier.level}: unknown case {case!r}")
            elif case in where:
                problems.append(
                    f"{c.id}.tier{tier.level}: case {case!r} appears in blocks {where[case]} and {b}"
                )
            else:
                where[case] = b
    missing = set(c.cases) - set(where)
    if missing:
        problems.append(f"{c.id}.tier{tier.level}: cases not in any block {sorted(missing)}")
    return problems


def _declaration_problems(c: Concept, tier: Tier) -> list[str]:
    problems: list[str] = []
    t = f"{c.id}.tier{tier.level}"
    by_id = {p.id: p for p in c.properties}
    for pid in set(tier.preserves) & set(tier.omits):
        problems.append(f"{t}: property {pid!r} both preserved and omitted")
    for pid in list(tier.preserves) + list(tier.omits):
        if pid not in by_id:
            problems.append(f"{t}: unknown property {pid!r}")
    desc = descending(c, tier)
    for pid in tier.preserves:
        if pid in by_id and pid not in desc:
            block = failing_block(c, tier, by_id[pid])
            problems.append(f"{t}: preserves {pid!r} but it varies on block {block}")
    for pid in tier.omits:
        if pid in by_id and pid in desc:
            problems.append(f"{t}: omits {pid!r} but it is constant on every block")
    for pid in pids_of(c):
        if pid not in tier.preserves and pid not in tier.omits:
            problems.append(f"{t}: property {pid!r} is neither preserved nor omitted")
    return problems


def pids_of(c: Concept) -> list[str]:
    return [p.id for p in c.properties]


def _bridge_problems(c: Concept, tier: Tier, nxt: Tier | None) -> list[str]:
    problems: list[str] = []
    t = f"{c.id}.tier{tier.level}"
    b = tier.bridge
    if nxt is None:
        if b is not None:
            problems.append(f"{t}: finest tier must not have a bridge")
        return problems
    if b is None:
        return [f"{t}: missing bridge to tier {nxt.level}"]
    by_id = {p.id: p for p in c.properties}
    if b.property not in by_id:
        return [f"{t}: bridge property {b.property!r} is unknown"]
    p = by_id[b.property]
    if b.property in descending(c, tier):
        problems.append(f"{t}: bridge property {b.property!r} already descends here")
    if b.property not in nxt.preserves:
        problems.append(f"{t}: bridge property {b.property!r} is not preserved at tier {nxt.level}")
    x, y = b.witness
    if x == y:
        problems.append(f"{t}: bridge witness must be two distinct cases")
    elif x not in c.cases or y not in c.cases:
        problems.append(f"{t}: bridge witness uses unknown case {x!r} or {y!r}")
    else:
        same = [block for block in tier.blocks if x in block and y in block]
        if not same:
            problems.append(f"{t}: witness ({x}, {y}) is not identified at this tier")
        if any(x in block and y in block for block in nxt.blocks):
            problems.append(f"{t}: witness ({x}, {y}) is not separated at tier {nxt.level}")
        if value_key(p.values.get(x)) == value_key(p.values.get(y)):
            problems.append(
                f"{t}: witness ({x}, {y}) does not separate {b.property!r}: both give {p.values.get(x)!r}"
            )
    return problems
