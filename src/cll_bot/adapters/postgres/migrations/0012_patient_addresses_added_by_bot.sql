-- Addresses the bot adds when a caller gives a new one for a home sampling (the user, 2026-11-27), in
-- the same table against the booking's number, marked added_by_bot, with the next id after the highest.
-- They have no map position (nothing turns an address into one yet). A reload of Fleet's data keeps them.

ALTER TABLE patient_addresses ADD COLUMN added_by_bot boolean NOT NULL DEFAULT false;
