-- Doctors exactly as delivered, in one table: every value is stored as the source text, unchanged.
-- Columns must match the fields of cll_bot.core.models.Doctor, in source order. Nothing else is
-- stored, so the row order of the file is not kept. Replaces the two doctor_directory tables.

DROP TABLE doctor_directory;
DROP TABLE doctor_directory_sections;

CREATE TABLE doctors (
    sr                  text NOT NULL,
    department          text NOT NULL,
    doctor_name         text NOT NULL,
    designation         text NOT NULL,
    qualifications      text NOT NULL,
    appointment_type    text NOT NULL,
    fee                 text NOT NULL,
    timing              text NOT NULL,
    days                text NOT NULL,
    status              text NOT NULL,
    appointment_contact text NOT NULL,
    area                text NOT NULL,
    address             text NOT NULL,
    comments            text NOT NULL
);

-- Fuzzy lookup of what callers say ("Dr Sara", "gynae") against names and departments.
CREATE INDEX doctors_doctor_name_trgm ON doctors USING gin (doctor_name gin_trgm_ops);
CREATE INDEX doctors_department_trgm ON doctors USING gin (department gin_trgm_ops);
