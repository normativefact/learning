-- Background FSRS review state for non-atomic (concept, rung) retention checks.
-- Dedicated least-privilege study_scheduler role reads graph/items/events and
-- maintains review_state without touching item_keys or writing study_events.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'study_scheduler') THEN
        CREATE ROLE study_scheduler LOGIN;
    END IF;
    ALTER ROLE study_scheduler LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT;
    IF EXISTS (
        SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member
        WHERE r.rolname = 'study_scheduler'
    ) THEN
        RAISE EXCEPTION 'role study_scheduler is a member of another role; revoke it first';
    END IF;
END
$$;

CREATE TABLE review_state (
    concept_id      TEXT NOT NULL REFERENCES concepts(id) ON DELETE RESTRICT,
    rung            rung_level NOT NULL,
    stability       DOUBLE PRECISION,
    difficulty      DOUBLE PRECISION,
    due_at          TIMESTAMPTZ NOT NULL,
    last_review_at  TIMESTAMPTZ,
    reps            INTEGER NOT NULL DEFAULT 0 CHECK (reps >= 0),
    lapses          INTEGER NOT NULL DEFAULT 0 CHECK (lapses >= 0),
    state           TEXT NOT NULL CHECK (state IN ('learning', 'review', 'relearning')),
    last_event_id   BIGINT REFERENCES study_events(id) ON DELETE RESTRICT,
    fsrs_card       JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (concept_id, rung)
);

CREATE INDEX idx_review_state_due ON review_state (due_at ASC);

CREATE TRIGGER trg_review_state_updated_at
BEFORE UPDATE ON review_state
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

REVOKE ALL ON TABLE review_state FROM PUBLIC;

GRANT USAGE ON SCHEMA public TO study_scheduler;
GRANT SELECT ON TABLE concepts, concept_rungs, edges, items, study_events TO study_scheduler;
GRANT SELECT, INSERT, UPDATE ON TABLE review_state TO study_scheduler;

-- RLS is enabled on study_events: allow study_scheduler read-only access.
CREATE POLICY study_events_scheduler_read ON study_events FOR SELECT
    TO study_scheduler USING (true);

-- study_agent and study_grader may read review_state for due-reviews and telemetry.
GRANT SELECT ON TABLE review_state TO study_agent, study_grader;
