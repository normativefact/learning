-- Core knowledge graph schema for the study database.
-- schema_migrations is managed by scripts/db_bootstrap.py.
--
-- Grants below are a boundary ONLY if each process connects directly as its
-- own role with a credential the other processes cannot read. Under the
-- devenv `trust` pg_hba any local process can connect as any role, including
-- the superuser. Never sandbox with SET ROLE: the sandboxed SQL can RESET ROLE.

DO $$
DECLARE
    role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['study_agent', 'study_writer', 'study_grader'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
            EXECUTE format('CREATE ROLE %I LOGIN', role_name);
        END IF;
        -- Roles are cluster-wide and may predate this database: re-assert attributes.
        EXECUTE format(
            'ALTER ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT',
            role_name
        );
        -- Membership (e.g. pg_read_all_data, or another study_* role) bypasses every grant here.
        IF EXISTS (
            SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member
            WHERE r.rolname = role_name
        ) THEN
            RAISE EXCEPTION 'role % is a member of another role; revoke it first', role_name;
        END IF;
    END LOOP;
END
$$;

CREATE DOMAIN rung_level AS SMALLINT CHECK (VALUE BETWEEN 0 AND 4);
CREATE DOMAIN curation_status AS TEXT
    CHECK (VALUE IN ('model_only', 'source_grounded', 'cross_checked', 'validated', 'disputed', 'retired'));

CREATE FUNCTION set_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

CREATE TABLE concepts (
    id TEXT PRIMARY KEY CHECK (id ~ '^[a-z0-9][a-z0-9:_-]*$'),
    title TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'concept' CHECK (length(btrim(kind)) > 0),
    domain TEXT,
    zoom SMALLINT NOT NULL DEFAULT 1 CHECK (zoom >= 0),
    is_external BOOLEAN NOT NULL DEFAULT FALSE,
    volatility TEXT NOT NULL DEFAULT 'stable'
        CHECK (volatility IN ('stable', 'slow', 'fast')),
    status curation_status NOT NULL DEFAULT 'model_only',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_concepts_domain_zoom ON concepts (domain, zoom);

CREATE TRIGGER trg_concepts_updated_at
BEFORE UPDATE ON concepts
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE concept_aliases (
    alias TEXT PRIMARY KEY CHECK (length(alias) > 0 AND alias = lower(btrim(alias))),
    concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_concept_aliases_concept_id ON concept_aliases (concept_id);

CREATE TABLE concept_rungs (
    concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    rung rung_level NOT NULL,
    summary TEXT NOT NULL,
    status curation_status NOT NULL DEFAULT 'model_only',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (concept_id, rung)
);

CREATE TRIGGER trg_concept_rungs_updated_at
BEFORE UPDATE ON concept_rungs
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE edges (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    from_rung rung_level,
    to_concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    to_rung rung_level,
    kind TEXT NOT NULL CHECK (kind IN ('requires', 'encompasses', 'contains', 'generalizes', 'contrasts', 'related')),
    clause_id SMALLINT NOT NULL DEFAULT 0 CHECK (clause_id >= 0),
    weight REAL CHECK (weight IS NULL OR (weight >= 0.0 AND weight <= 1.0)),
    status curation_status NOT NULL DEFAULT 'model_only',
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (from_concept_id <> to_concept_id),
    -- A prerequisite floor connects (from_concept, from_rung) -> (to_concept, to_rung);
    -- use from_rung = 0 for an entry-level floor.
    CHECK (kind <> 'requires' OR (from_rung IS NOT NULL AND to_rung IS NOT NULL)),
    -- Its index also serves (from_concept_id, kind, from_rung) lookups and FK cascades.
    UNIQUE NULLS NOT DISTINCT (from_concept_id, kind, from_rung, to_concept_id, to_rung, clause_id)
);

CREATE INDEX idx_edges_to_kind ON edges (to_concept_id, kind);

CREATE TRIGGER trg_edges_updated_at
BEFORE UPDATE ON edges
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE evidence (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    target_type TEXT NOT NULL CHECK (target_type IN ('concept', 'concept_rung', 'edge', 'item')),
    target_id TEXT NOT NULL,
    target_rung rung_level,
    supersedes_id BIGINT REFERENCES evidence(id) ON DELETE RESTRICT,
    source_kind TEXT NOT NULL
        CHECK (source_kind IN ('local_source', 'textbook', 'mathlib', 'syllabus', 'model', 'inferred', 'human', 'learner')),
    source_ref TEXT NOT NULL,
    quote TEXT,
    alignment TEXT NOT NULL DEFAULT 'inferred'
        CHECK (alignment IN ('exact', 'fuzzy', 'inferred', 'ungrounded')),
    verdict TEXT,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((target_type = 'concept_rung') = (target_rung IS NOT NULL)),
    CHECK (supersedes_id IS NULL OR supersedes_id <> id)
);

CREATE INDEX idx_evidence_target ON evidence (target_type, target_id, target_rung);
CREATE INDEX idx_evidence_supersedes_id ON evidence (supersedes_id)
    WHERE supersedes_id IS NOT NULL;

CREATE TABLE items (
    id TEXT PRIMARY KEY CHECK (id ~ '^[a-z0-9][a-z0-9:_-]*$'),
    concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE RESTRICT,
    rung rung_level NOT NULL,
    atomicity TEXT NOT NULL CHECK (atomicity IN ('atomic', 'non_atomic')),
    kind TEXT NOT NULL CHECK (length(btrim(kind)) > 0),
    prompt_md TEXT NOT NULL,
    anki_sync_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    anki_note_id BIGINT UNIQUE,
    anki_synced_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('draft', 'active', 'superseded', 'retired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (NOT anki_sync_eligible OR atomicity = 'atomic')
);

CREATE INDEX idx_items_concept_rung ON items (concept_id, rung);

CREATE TRIGGER trg_items_updated_at
BEFORE UPDATE ON items
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Review history is keyed by item id, so a published item's content is immutable:
-- change it by inserting a new item and marking this one 'superseded'.
CREATE FUNCTION freeze_published_item() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status <> 'draft' AND (
        NEW.status = 'draft'
        OR (NEW.id, NEW.concept_id, NEW.rung, NEW.atomicity, NEW.kind, NEW.prompt_md)
           IS DISTINCT FROM (OLD.id, OLD.concept_id, OLD.rung, OLD.atomicity, OLD.kind, OLD.prompt_md)
    ) THEN
        RAISE EXCEPTION 'item % is %: supersede it instead of editing it', OLD.id, OLD.status
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_items_freeze_published
BEFORE UPDATE ON items
FOR EACH ROW EXECUTE FUNCTION freeze_published_item();

CREATE TABLE item_keys (
    item_id TEXT PRIMARY KEY REFERENCES items(id) ON DELETE CASCADE,
    verifier_kind TEXT NOT NULL
        CHECK (verifier_kind IN ('rubric', 'exact', 'numeric', 'sympy', 'choice', 'code_test')),
    key_md TEXT NOT NULL,
    verifier_spec JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE study_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- clock_timestamp(): events written in one transaction must not tie for ordering.
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    event_type TEXT NOT NULL
        CHECK (event_type IN ('attempt', 'grade', 'floor_flag', 'self_report', 'status_change', 'anki_sync')),
    actor TEXT NOT NULL DEFAULT current_user,
    -- Set by importers and backfills so a re-run cannot double-count reviews.
    idempotency_key TEXT UNIQUE,
    goal_id TEXT,
    concept_id TEXT REFERENCES concepts(id) ON DELETE RESTRICT,
    rung rung_level,
    item_id TEXT REFERENCES items(id) ON DELETE RESTRICT,
    domain_spec_id TEXT,
    method_id TEXT,
    score REAL CHECK (score IS NULL OR (score >= 0.0 AND score <= 1.0)),
    verdict TEXT CHECK (verdict IS NULL OR verdict IN ('correct', 'partial', 'incorrect', 'empty', 'not_demonstrated')),
    status_band TEXT CHECK (status_band IS NULL OR status_band IN ('green', 'orange', 'red')),
    latency_ms INTEGER CHECK (latency_ms IS NULL OR latency_ms >= 0),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    CHECK (verdict IS NULL OR event_type = 'grade')
);

CREATE INDEX idx_study_events_concept_time ON study_events (concept_id, occurred_at DESC);
CREATE INDEX idx_study_events_item_time ON study_events (item_id, occurred_at DESC);

-- Only the grader may record grades, and nobody may forge another role's events.
ALTER TABLE study_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY study_events_read ON study_events FOR SELECT
    TO study_agent, study_grader USING (true);
CREATE POLICY study_events_agent_insert ON study_events FOR INSERT
    TO study_agent WITH CHECK (actor = current_user AND event_type <> 'grade');
CREATE POLICY study_events_grader_insert ON study_events FOR INSERT
    TO study_grader WITH CHECK (actor = current_user AND event_type = 'grade');

REVOKE ALL ON TABLE concepts, concept_aliases, concept_rungs, edges, evidence, items, item_keys, study_events FROM PUBLIC;

-- Identity columns need no sequence grants; none are given.
GRANT USAGE ON SCHEMA public TO study_agent, study_writer, study_grader;

-- study_agent: graph curation and learner interaction, no item key access.
-- Evidence is append-only so provenance cannot be rewritten after the fact.
GRANT SELECT, INSERT, UPDATE ON TABLE concepts, concept_rungs, edges TO study_agent;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE concept_aliases TO study_agent;
GRANT SELECT, INSERT ON TABLE evidence TO study_agent;
GRANT SELECT ON TABLE items TO study_agent;
GRANT SELECT, INSERT ON TABLE study_events TO study_agent;
REVOKE ALL ON TABLE item_keys FROM study_agent;

-- study_writer: item and key authoring.
GRANT SELECT ON TABLE concepts, concept_aliases, concept_rungs, edges, evidence TO study_writer;
GRANT SELECT, INSERT, UPDATE ON TABLE items, item_keys TO study_writer;

-- study_grader: read everything including keys, record grade events.
GRANT SELECT ON TABLE concepts, concept_aliases, concept_rungs, edges, evidence, items, item_keys TO study_grader;
GRANT SELECT, INSERT ON TABLE study_events TO study_grader;
