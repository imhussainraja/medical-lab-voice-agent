-- Patients the bot adds when a caller names one not registered on their number (the user, 2026-11-27).
-- They go in the same table, marked added_by_bot (ids: see 0011).

ALTER TABLE patients ADD COLUMN added_by_bot boolean NOT NULL DEFAULT false;

CREATE SEQUENCE patients_added_id;
