-- Doctor directory exactly as delivered: every value is stored as the source text, unchanged.
-- Columns of doctor_directory must match the fields of cll_bot.core.models.DirectoryEntry.

CREATE TABLE doctor_directory_sections (
    id          bigserial PRIMARY KEY,
    source_file text        NOT NULL,
    position    integer     NOT NULL,                 -- order of the section in the file
    title       text        NOT NULL,
    details     text[]      NOT NULL DEFAULT '{}',    -- lines under the title (address, contact)
    loaded_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_file, position)
);

CREATE TABLE doctor_directory (
    id                  bigserial PRIMARY KEY,
    section_id          bigint  NOT NULL REFERENCES doctor_directory_sections (id) ON DELETE CASCADE,
    source_row          integer NOT NULL,             -- 1-based row number in the source file
    sr                  text    NOT NULL,
    department          text    NOT NULL,
    doctor_name         text    NOT NULL,
    designation         text    NOT NULL,
    qualifications      text    NOT NULL,
    appointment_type    text    NOT NULL,
    fee                 text    NOT NULL,
    timing              text    NOT NULL,
    days                text    NOT NULL,
    status              text    NOT NULL,
    appointment_contact text    NOT NULL,
    area                text    NOT NULL,
    address             text    NOT NULL,
    comments            text    NOT NULL,
    UNIQUE (section_id, source_row)
);

-- Fuzzy lookup of what callers say ("Dr Sara", "gynae") against names and departments.
CREATE INDEX doctor_directory_doctor_name_trgm ON doctor_directory USING gin (doctor_name gin_trgm_ops);
CREATE INDEX doctor_directory_department_trgm ON doctor_directory USING gin (department gin_trgm_ops);
