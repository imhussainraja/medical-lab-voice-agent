"""The call-center test cases' lab data (Call_Center_Bot_Test_Cases.md, "Seed data") in a database of its own.

Usage: python scripts/eval/call_center/fixtures.py

Makes the Postgres database `cll_testcases` (never the bot's own `cll`), brings its schema up to date with
the project's migrations, and fills `test` and `doctors` with only the fixture's rows. run_cases.py points
the bot's knowledge base at it with PGDATABASE; patients, saved addresses, open bookings and free times
come from seed.yaml in memory. Safe to re-run: the two tables are emptied and filled again.

The fixture gives no description, preparation or branch address: the gaps are filled with short plain text
(named in the report), so test_info and the doctor's details have something to tell.
"""

from __future__ import annotations

import asyncio
import os

import asyncpg
from dotenv import load_dotenv

from cll_bot.adapters.postgres.database import Database, DatabaseConfig
from cll_bot.adapters.postgres.migrate import migrate

DATABASE = "cll_testcases"
BOTH = "Male,Female"

# name, synonyms, rate, fasting, collected at home, genders, what it is for, preparation
TESTS = [
    ("CBC", "Complete Blood Count, Blood C/E", "1,200", "FALSE", "TRUE", BOTH,
     "To count the blood cells (anaemia, infection)", "None"),
    ("LFT", "Liver Function Test", "2,500", "FALSE", "TRUE", BOTH, "To check the liver", "None"),
    ("Lipid Profile", "Cholesterol, Lipid", "3,000", "TRUE", "TRUE", BOTH,
     "To check cholesterol and heart risk", "Fasting for 10 to 12 hours"),
    ("HbA1c", "Sugar, Glycated Haemoglobin, A1c", "2,200", "FALSE", "TRUE", BOTH,
     "Average blood sugar of the last 3 months", "None"),
    ("Vitamin D", "Vitamin D3, 25-OH Vitamin D", "4,500", "FALSE", "TRUE", BOTH,
     "To check the vitamin D level", "None"),
    ("PSA", "Prostate Specific Antigen", "3,500", "FALSE", "TRUE", "Male", "To check the prostate", "None"),
    ("Beta HCG", "Pregnancy test, HCG", "2,000", "FALSE", "TRUE", "Female", "To check for pregnancy", "None"),
    ("MRI Brain", "MRI", "18,000", "FALSE", "FALSE", BOTH, "A scan of the brain", "None"),
    ("Semen Analysis", "Semen", "1,800", "FALSE", "FALSE", "Male", "To check fertility", "None"),
]  # fmt: skip

# doctor, specialty, branch, days, timing, fee, status
DOCTORS = [
    ("Dr. Ahmed Khan", "Cardiologist", "Johar Town", "Mon, Wed, Fri", "05:00 PM – 08:00 PM", "3,000", "Available"),
    ("Dr. Bilal Ahmed", "Cardiologist", "DHA", "Tue, Thu", "10:00 AM – 01:00 PM", "2,500", "Available"),
    ("Dr. Ahmed Raza", "Child Specialist", "Johar Town", "Mon to Sat", "02:00 PM – 05:00 PM", "2,000", "Available"),
    ("Dr. Sara Malik", "Gynecologist", "Gulberg", "Tue, Thu, Sat", "11:00 AM – 02:00 PM", "3,500", "Available"),
    ("Dr. Imran Qureshi", "Dermatologist", "Gulberg", "Mon to Fri", "06:00 PM – 09:00 PM", "2,800", "On Leave"),
    ("Dr. Usman Ali", "General Physician", "Johar Town", "Mon to Sat", "09:00 AM – 01:00 PM", "1,500", "Available"),
    ("Dr. Nadia Butt", "General Physician", "Johar Town", "Mon to Sat", "02:00 PM – 06:00 PM", "1,500", "Available"),
    ("Dr. Kamran Shah", "General Physician", "Johar Town", "Mon to Fri", "07:00 PM – 10:00 PM", "1,800", "Available"),
    ("Dr. Zainab Iqbal", "General Physician", "Johar Town", "Sat, Sun", "10:00 AM – 02:00 PM", "1,500", "Available"),
]  # fmt: skip
BRANCH_ADDRESS = {
    "Johar Town": "Anonymous Lab, Johar Town branch, Lahore",
    "DHA": "Anonymous Lab, DHA branch, Lahore",
    "Gulberg": "Anonymous Lab, Gulberg branch, Lahore",
}


async def main() -> None:
    load_dotenv()
    admin = await asyncpg.connect()  # the bot's own database, only to make the test one
    if not await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", DATABASE):
        await admin.execute(f"CREATE DATABASE {DATABASE}")
    await admin.close()
    os.environ["PGDATABASE"] = DATABASE
    async with Database(DatabaseConfig.from_env()) as database:
        applied = await migrate(database)
        pool = await database.pool()
        async with pool.acquire() as conn, conn.transaction():
            await conn.execute("DELETE FROM test")
            await conn.execute("DELETE FROM doctors")
            for number, (name, synonyms, rate, fasting, home, genders, why, preparation) in enumerate(
                TESTS, 1
            ):
                await conn.execute(
                    "INSERT INTO test (id, code, name, synonyms, test_days, report_days, rate, report_date,"
                    " test_date, test_gender_translation, is_fasting, can_add, \"when\", why, requirement,"
                    " when_requested, what_tested, preparation_needed, how_used, anything_else, protocol,"
                    " disclaimer, service_charges) VALUES ($1, $2, $3, $4, '', 'DAILY', $5, '', '', $6, $7,"
                    " $8, '', $9, '', '', '', $10, '', '', '', '', '')",
                    number, f"T{number}", name, synonyms, rate, genders, fasting, home, why, preparation,
                )  # fmt: skip
            for number, (name, specialty, branch, days, timing, fee, status) in enumerate(DOCTORS, 1):
                await conn.execute(
                    "INSERT INTO doctors (sr, department, doctor_name, designation, qualifications,"
                    " appointment_type, fee, timing, days, status, appointment_contact, area, address,"
                    " comments)"
                    " VALUES ($1, $2, $3, $4, 'MBBS', 'Appointment Based', $5, $6, $7, $8, '-', $9, $10, '')",
                    str(number), specialty, name, specialty, fee, timing, days, status, branch,
                    BRANCH_ADDRESS[branch],
                )  # fmt: skip
        tests = await pool.fetchval("SELECT count(*) FROM test")
        doctors = await pool.fetchval("SELECT count(*) FROM doctors")
    print(f"{DATABASE}: migrations {', '.join(applied) or 'up to date'}; {tests} tests, {doctors} doctors")


if __name__ == "__main__":
    asyncio.run(main())
