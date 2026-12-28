-- A landmark near the house (the user, 2026-12-03): asked right after a new address in a home sampling,
-- kept with the booking and saved with the address the bot adds, so the address offered as saved next
-- time has it. Fleet's own addresses have none.

ALTER TABLE patient_addresses ADD COLUMN landmark text;
