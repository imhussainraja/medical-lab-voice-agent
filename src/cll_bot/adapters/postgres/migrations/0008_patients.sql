-- Patients as Fleet's patient search returns them (/services/searchpatient/{phone}), values unchanged.
-- Columns must match the fields of cll_bot.core.models.Patient, in order. Holds patient data (PII).
-- One phone number can have many patients (a family), so phone is indexed, not unique.

CREATE TABLE patients (
    id                  bigint    PRIMARY KEY,
    patient_number      text      NOT NULL,
    first_name          text      NOT NULL,
    last_name           text,
    father_husband_name text,
    age_sex             text,
    nic                 text,
    phone               text      NOT NULL,
    card_number         text,
    date_registered     timestamp,
    date_of_birth       date,
    location            integer,
    center              text,
    sex                 integer,
    user_id             text,
    email               text
);

CREATE INDEX patients_phone ON patients (phone);
