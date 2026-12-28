-- Patients the bot adds now get the next id after the highest and a patient number in Fleet's form
-- ("1001-26-20211842"), at the user's word (2026-11-27), instead of -1, -2, ... from a sequence.
-- added_by_bot still marks them.

DROP SEQUENCE patients_added_id;
