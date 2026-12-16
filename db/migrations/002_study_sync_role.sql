-- Dedicated least-privilege role for Anki sync (scripts/sync_anki.py).
-- Reads concepts, rungs, items, and item_keys to push atomic flashcards;
-- may update ONLY anki_note_id and anki_synced_at on items; and may append
-- ONLY event_type = 'anki_sync' rows (actor = 'study_sync') to study_events.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'study_sync') THEN
        CREATE ROLE study_sync LOGIN;
    END IF;
    ALTER ROLE study_sync LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT;
    IF EXISTS (
        SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member
        WHERE r.rolname = 'study_sync'
    ) THEN
        RAISE EXCEPTION 'role study_sync is a member of another role; revoke it first';
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO study_sync;
GRANT SELECT ON TABLE concepts, concept_rungs, item_keys TO study_sync;
GRANT SELECT, UPDATE (anki_note_id, anki_synced_at) ON TABLE items TO study_sync;
GRANT SELECT, INSERT ON TABLE study_events TO study_sync;

CREATE POLICY study_events_sync_read ON study_events FOR SELECT
    TO study_sync USING (true);
CREATE POLICY study_events_sync_insert ON study_events FOR INSERT
    TO study_sync WITH CHECK (actor = current_user AND event_type = 'anki_sync');
