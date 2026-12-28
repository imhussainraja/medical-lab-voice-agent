"""Calls to CLL's forms agent for the tests: scripted turns of a home sampling in the design's order
(number, patient, address, tests, discount card, day, time, read-back, payment, remark), and `made` to
build one."""

from __future__ import annotations

from datetime import date, timedelta

from agent_calls import Turns, script
from cll_fakes import CALLER, ports
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.conversation import CllFormsConversation

ALWAYS = {
    "start_home_sampling",
    "start_update_booking",
    "start_cancel_booking",
    "start_doctor_appointment",
    "test_info",
    "off_script",
    "request_so_far",
    "stop_request",
    "transfer_to_human",
    "end_call",
}
TOMORROW = (date.today() + timedelta(days=1)).isoformat()

START_HOME: Turns = [("ghar pe test karwana hai", [tool("start_home_sampling", tests=[]), text("Number?")])]
OWN_NUMBER: Turns = [("isi number par", [tool("record_phone", phone=CALLER), text("Mareez?")])]
PATIENT: Turns = [("Test Caller ke liye", [tool("record_patient", name="Test Caller"), text("Pata?")])]
SAVED_ADDRESS: Turns = [
    ("House 1 DHA", [tool("choose_saved_address", address="House 1 DHA"), text("Kaunsa test?")])
]
TO_TESTS: Turns = [*OWN_NUMBER, *PATIENT, *SAVED_ADDRESS]
CBC: Turns = [("CBC", [tool("add_tests", tests=["CBC"]), text("Card hai?")])]
NO_CARD: Turns = [("nahi", [tool("apply_discount", card="none"), text("Kis din?")])]
DAY_AND_TIME: Turns = [
    ("kal", [tool("choose_day", day=TOMORROW), text("Kis waqt?")]),
    ("10 baje", [tool("choose_time", time="10:00 AM"), text("Theek hai?")]),
]
TO_READ_BACK: Turns = [*TO_TESTS, *CBC, *NO_CARD, *DAY_AND_TIME]
YES: Turns = [("haan", [tool("confirm_booking", caller_said="haan"), text("Payment?")])]
PAID: Turns = [
    ("cash", [tool("choose_payment", method="cash"), text("Koi baat?")]),
    ("nahi", [tool("record_remark", remark="none"), text("Booking ho gayi.")]),
]
CONFIRM: Turns = [*YES, *PAID]


def made(make, *parts: Turns, fleet=None):
    """The forms conversation on fake lab data (`fleet` replaces Fleet) and a scripted LLM playing
    `parts`: (conversation, the caller's words, the scripted LLM, the call log, the fakes)."""
    said, answers = script(*parts, greeting=False)  # the agent says a fixed welcome, without the LLM
    fakes = ports(fleet)
    conversation, chat, log = make(*answers, conversation=CllFormsConversation, **fakes)
    return conversation, said, chat, log, fakes
