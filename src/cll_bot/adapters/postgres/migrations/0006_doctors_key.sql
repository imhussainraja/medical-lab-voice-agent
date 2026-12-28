-- A doctor is identified by area + name (the table has no id column, by request). Keeping that
-- pair unique makes a load with a duplicate fail instead of making knowledge lookups ambiguous.

CREATE UNIQUE INDEX doctors_area_doctor_name ON doctors (area, doctor_name);
