-- Conversation state per call (plan E2), so a worker restart does not drop a call.
-- state holds cll_bot.core.models.Session as JSON. It can hold patient data, so rows expire:
-- an expired row is never returned and is deleted on a later save.

CREATE TABLE sessions (
    call_id    text        PRIMARY KEY,
    state      jsonb       NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

CREATE INDEX sessions_expires_at ON sessions (expires_at);
