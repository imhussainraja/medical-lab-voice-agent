-- A request's status (the user, 2026-12-01: a home sampling booking can be changed or cancelled by the
-- caller; a cancelled one is kept, marked cancelled) and when it was last changed. Bookings are found by
-- the number in their data.

ALTER TABLE workflow_requests
    ADD COLUMN status     text        NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'cancelled')),
    ADD COLUMN updated_at timestamptz;

CREATE INDEX workflow_requests_open_phone ON workflow_requests (workflow, (data ->> 'phone'))
    WHERE status = 'open';
