"""CLL's data for the agents, through the ports the container gives (no LiveKit here).

One class per kind of data, joined in `CllServices`, which the jobs use: lab tests and doctors (the
knowledge base), the caller (the lab system: patients, saved addresses, free times), bookings (the
request store) and discount cards. A call gets its own copy from `for_call`, which tells that call's
listeners of each lab-system failure.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from cll_bot.adapters.livekit_agents.cll.services._reporting import Report, unreported
from cll_bot.adapters.livekit_agents.cll.services.bookings import Bookings
from cll_bot.adapters.livekit_agents.cll.services.caller import Caller
from cll_bot.adapters.livekit_agents.cll.services.discounts import Discounts
from cll_bot.adapters.livekit_agents.cll.services.doctors import Doctors
from cll_bot.adapters.livekit_agents.cll.services.lab_tests import LabTests, at_home, suits
from cll_bot.core.ports.home_sampling import HomeSampling
from cll_bot.core.ports.knowledge import KnowledgeBase
from cll_bot.core.ports.patients import PatientLookup
from cll_bot.core.ports.requests import RequestStore

__all__ = ["CllServices", "at_home", "suits"]


@dataclass
class CllServices(LabTests, Doctors, Caller, Bookings, Discounts):
    knowledge: KnowledgeBase  # tests, doctors, specialties, branches (Postgres)
    patients: PatientLookup  # patients and addresses on a number (Postgres, or Fleet)
    home_sampling: HomeSampling  # free visit times at an address (Fleet)
    requests: RequestStore  # keeps bookings for the team until a lab booking API exists
    report: Report = field(default=unreported, repr=False, compare=False)

    def for_call(self, report: Report) -> CllServices:
        """The same ports, telling one call of each lab-system failure; the shared services close them."""
        return replace(self, report=report)

    async def close(self) -> None:
        for port in (self.knowledge, self.patients, self.home_sampling, self.requests):
            await port.close()
