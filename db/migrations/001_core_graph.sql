-- Core knowledge graph schema for the study database.
-- schema_migrations is managed by scripts/db_bootstrap.py.

DO $$
DECLARE
    role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['study_agent', 'study_writer', 'study_grader'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
            EXECUTE format(
                'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT',
                role_name
            );
        END IF;
    END LOOP;
END
$$;

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger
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
    parent_id TEXT REFERENCES concepts(id) ON DELETE SET NULL,
    is_external BOOLEAN NOT NULL DEFAULT FALSE,
    volatility TEXT NOT NULL DEFAULT 'stable'
        CHECK (volatility IN ('stable', 'slow', 'fast')),
    status TEXT NOT NULL DEFAULT 'model_only'
        CHECK (status IN ('model_only', 'source_grounded', 'cross_checked', 'validated', 'disputed', 'retired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (parent_id IS NULL OR parent_id <> id)
);

CREATE INDEX idx_concepts_domain_zoom ON concepts (domain, zoom);
CREATE INDEX idx_concepts_parent_id ON concepts (parent_id);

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
    rung SMALLINT NOT NULL CHECK (rung BETWEEN 0 AND 4),
    summary TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'model_only'
        CHECK (status IN ('model_only', 'source_grounded', 'cross_checked', 'validated', 'disputed', 'retired')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (concept_id, rung)
);

CREATE TRIGGER trg_concept_rungs_updated_at
BEFORE UPDATE ON concept_rungs
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE edges (
    id BIGSERIAL PRIMARY KEY,
    from_concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    from_rung SMALLINT CHECK (from_rung IS NULL OR from_rung BETWEEN 0 AND 4),
    to_concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    to_rung SMALLINT CHECK (to_rung IS NULL OR to_rung BETWEEN 0 AND 4),
    kind TEXT NOT NULL CHECK (kind IN ('requires', 'encompasses', 'contains', 'generalizes', 'contrasts', 'related')),
    clause_id SMALLINT NOT NULL DEFAULT 0 CHECK (clause_id >= 0),
    weight REAL CHECK (weight IS NULL OR (weight >= 0.0 AND weight <= 1.0)),
    status TEXT NOT NULL DEFAULT 'model_only'
        CHECK (status IN ('model_only', 'source_grounded', 'cross_checked', 'validated', 'disputed', 'retired')),
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (from_concept_id <> to_concept_id),
    UNIQUE NULLS NOT DISTINCT (from_concept_id, from_rung, to_concept_id, to_rung, kind, clause_id)
);

CREATE INDEX idx_edges_from_kind ON edges (from_concept_id, kind);
CREATE INDEX idx_edges_to_kind ON edges (to_concept_id, kind);

CREATE TABLE evidence (
    id BIGSERIAL PRIMARY KEY,
    target_type TEXT NOT NULL CHECK (target_type IN ('concept', 'concept_rung', 'edge', 'item')),
    target_id TEXT NOT NULL,
    target_rung SMALLINT CHECK (target_rung IS NULL OR target_rung BETWEEN 0 AND 4),
    source_kind TEXT NOT NULL
        CHECK (source_kind IN ('local_source', 'textbook', 'mathlib', 'syllabus', 'model', 'inferred', 'human', 'learner')),
    source_ref TEXT NOT NULL,
    quote TEXT,
    alignment TEXT NOT NULL DEFAULT 'inferred'
        CHECK (alignment IN ('exact', 'fuzzy', 'inferred', 'ungrounded')),
    verdict TEXT,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((target_type = 'concept_rung') = (target_rung IS NOT NULL))
);

CREATE INDEX idx_evidence_target ON evidence (target_type, target_id, target_rung);

CREATE TABLE items (
    id TEXT PRIMARY KEY CHECK (id ~ '^[a-z0-9][a-z0-9:_-]*$'),
    concept_id TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    rung SMALLINT NOT NULL CHECK (rung BETWEEN 0 AND 4),
    atomicity TEXT NOT NULL CHECK (atomicity IN ('atomic', 'non_atomic')),
    kind TEXT NOT NULL CHECK (length(btrim(kind)) > 0),
    prompt_md TEXT NOT NULL,
    anki_sync_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    anki_note_id BIGINT UNIQUE,
    anki_synced_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('draft', 'active', 'superseded', 'retired')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (NOT anki_sync_eligible OR atomicity = 'atomic')
);

CREATE INDEX idx_items_concept_rung ON items (concept_id, rung);
CREATE INDEX idx_items_anki_pending ON items (anki_sync_eligible, anki_synced_at)
    WHERE anki_sync_eligible = TRUE;

CREATE TABLE item_keys (
    item_id TEXT PRIMARY KEY REFERENCES items(id) ON DELETE CASCADE,
    verifier_kind TEXT NOT NULL
        CHECK (verifier_kind IN ('rubric', 'exact', 'numeric', 'sympy', 'choice', 'code_test')),
    key_md TEXT NOT NULL,
    verifier_spec JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE study_events (
    id BIGSERIAL PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    event_type TEXT NOT NULL
        CHECK (event_type IN ('attempt', 'grade', 'floor_flag', 'self_report', 'status_change', 'anki_sync')),
    goal_id TEXT,
    concept_id TEXT REFERENCES concepts(id) ON DELETE SET NULL,
    rung SMALLINT CHECK (rung IS NULL OR rung BETWEEN 0 AND 4),
    item_id TEXT REFERENCES items(id) ON DELETE SET NULL,
    domain_spec_id TEXT,
    method_id TEXT,
    score REAL CHECK (score IS NULL OR (score >= 0.0 AND score <= 1.0)),
    verdict TEXT CHECK (verdict IS NULL OR verdict IN ('correct', 'partial', 'incorrect', 'empty', 'not_demonstrated')),
    status_band TEXT CHECK (status_band IS NULL OR status_band IN ('green', 'orange', 'red')),
    latency_ms INTEGER CHECK (latency_ms IS NULL OR latency_ms >= 0),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX idx_study_events_concept_time ON study_events (concept_id, occurred_at DESC);
CREATE INDEX idx_study_events_item_time ON study_events (item_id, occurred_at DESC);
CREATE INDEX idx_study_events_domain_method ON study_events (domain_spec_id, method_id)
    WHERE method_id IS NOT NULL;

REVOKE ALL ON TABLE concepts, concept_aliases, concept_rungs, edges, evidence, items, item_keys, study_events FROM PUBLIC;

GRANT USAGE ON SCHEMA public TO study_agent, study_writer, study_grader;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO study_agent, study_writer, study_grader;

-- study_agent: graph curation and learner interaction, no item key access.
GRANT SELECT, INSERT, UPDATE ON TABLE concepts, concept_rungs, edges, evidence TO study_agent;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE concept_aliases TO study_agent;
GRANT SELECT ON TABLE items TO study_agent;
GRANT SELECT, INSERT ON TABLE study_events TO study_agent;
REVOKE ALL ON TABLE item_keys FROM study_agent;

-- study_writer: item and key authoring.
GRANT SELECT ON TABLE concepts, concept_aliases, concept_rungs, edges, evidence TO study_writer;
GRANT SELECT, INSERT, UPDATE ON TABLE items, item_keys TO study_writer;

-- study_grader: read everything including keys, record grading events.
GRANT SELECT ON TABLE concepts, concept_aliases, concept_rungs, edges, evidence, items, item_keys TO study_grader;
GRANT SELECT, INSERT ON TABLE study_events TO study_grader;
