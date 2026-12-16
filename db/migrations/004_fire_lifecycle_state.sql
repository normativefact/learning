-- Add FIRe lifecycle state and implicit repetition tracking to review_state.
--
-- lifecycle_state:
--   - active:   scheduled in explicit review queue (low R, top-down batched)
--   - subsumed: covered by mastered higher rungs or mastered encompassing parents (sum(w) >= 1.0);
--               hidden from explicit queue, updated via FIRe credit or reopened on parent failure
--   - dormant:  part of a finished goal not currently in active use;
--               excluded from daily queue while FSRS passively tracks estimated retrievability

ALTER TABLE review_state
    ADD COLUMN lifecycle_state TEXT NOT NULL DEFAULT 'active'
        CHECK (lifecycle_state IN ('active', 'subsumed', 'dormant')),
    ADD COLUMN implicit_credit_count INTEGER NOT NULL DEFAULT 0
        CHECK (implicit_credit_count >= 0),
    ADD COLUMN last_implicit_at TIMESTAMPTZ;

CREATE INDEX idx_review_state_active_due
    ON review_state (due_at ASC)
    WHERE lifecycle_state = 'active';
