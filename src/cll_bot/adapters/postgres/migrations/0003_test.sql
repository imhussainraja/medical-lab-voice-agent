-- Home-sampling test list exactly as delivered: every value is stored as the source text, unchanged.
-- Columns before loaded_at must match the fields of cll_bot.core.models.LabTest, in source order.
-- "when" is a reserved word, so it has to be quoted in hand-written queries.

CREATE TABLE test (
    id                      integer     PRIMARY KEY,  -- the source ID column
    code                    text        NOT NULL,
    name                    text        NOT NULL,
    synonyms                text        NOT NULL,
    test_days               text        NOT NULL,
    report_days             text        NOT NULL,
    rate                    text        NOT NULL,
    report_date             text        NOT NULL,
    test_date               text        NOT NULL,
    test_gender_translation text        NOT NULL,
    is_fasting              text        NOT NULL,
    can_add                 text        NOT NULL,
    "when"                  text        NOT NULL,
    why                     text        NOT NULL,
    requirement             text        NOT NULL,
    when_requested          text        NOT NULL,
    what_tested             text        NOT NULL,
    preparation_needed      text        NOT NULL,
    how_used                text        NOT NULL,
    anything_else           text        NOT NULL,
    protocol                text        NOT NULL,
    disclaimer              text        NOT NULL,
    service_charges         text        NOT NULL,
    loaded_at               timestamptz NOT NULL DEFAULT now()
);

-- Fuzzy lookup of what callers say ("cbc", "sugar test") against names and synonyms.
CREATE INDEX test_name_trgm ON test USING gin (name gin_trgm_ops);
CREATE INDEX test_synonyms_trgm ON test USING gin (synonyms gin_trgm_ops);
CREATE INDEX test_code ON test (code);
