"""Look up a caller's patients, saved addresses and each address's home-sampling time slots.

Goes through the configured PatientLookup (Postgres by default) and HomeSampling (Fleet) adapters.
Usage: python scripts/find_patient.py 03009999999 [--date 2026-11-03]
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date

from dotenv import load_dotenv

from cll_bot.config.container import Container
from cll_bot.core.ports import HomeSampling, PatientLookup


async def main(phone: str, day: date) -> None:
    load_dotenv()
    container = Container.from_env()
    lookup: PatientLookup = container.build("patients")
    home_sampling: HomeSampling = container.build("home_sampling")
    try:
        patients, addresses = await asyncio.gather(lookup.find_by_phone(phone), lookup.find_addresses(phone))
        slots = await asyncio.gather(*(home_sampling.time_slots(a, day) for a in addresses))
    finally:
        await asyncio.gather(lookup.close(), home_sampling.close())
    for p in patients:
        name = f"{p.first_name} {p.last_name or ''}".strip()
        print(f"{p.patient_number:20} {name}  ({p.age_sex or ''})  {p.center or ''}")
    print(f"{len(patients)} patients")
    for a, open_slots in zip(addresses, slots, strict=True):
        print(f"{a.id:<10} {a.address or ''}  ({a.latitude}, {a.longitude})  verified={a.verified}")
        times = ", ".join(s.time.strftime("%H:%M") for s in open_slots)
        print(f"           {len(open_slots)} slots on {day}: {times}")
    print(f"{len(addresses)} addresses")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("phone")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    asyncio.run(main(args.phone, args.date))
