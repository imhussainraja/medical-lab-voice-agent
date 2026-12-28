-- Saved addresses as Fleet's patient address service returns them (/Comunication/patientaddress/),
-- values unchanged, plus the mobile number they were asked for (Fleet's answer leaves it out).
-- Columns must match the fields of cll_bot.core.models.SavedAddress, in order. Holds patient data (PII).
-- numeric keeps the coordinates' digits ("31.512600").

CREATE TABLE patient_addresses (
    id               bigint      NOT NULL,
    customer         bigint,
    address          text,
    latitude         numeric,
    longitude        numeric,
    verified         boolean,
    verified_at      timestamptz,
    is_valid         boolean,
    created          timestamptz,
    modified         timestamptz,
    google_address   text,
    google_latitude  numeric,
    google_longitude numeric,
    mobile           text        NOT NULL,
    PRIMARY KEY (mobile, id)
);
