-- Requests workflows submit (e.g. home sampling bookings) while no lab system API takes them.
-- Holds patient data. id is the reference read out to the caller.

CREATE TABLE workflow_requests (
    id         bigserial   PRIMARY KEY,
    workflow   text        NOT NULL,
    call_id    text        NOT NULL,
    data       jsonb       NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX workflow_requests_workflow_created ON workflow_requests (workflow, created_at);
