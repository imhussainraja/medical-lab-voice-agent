"""CLL's doctor appointment job, on a scripted LLM and fake lab data."""

from __future__ import annotations

from agent_calls import Turns, last, outputs, run
from cll_calls import made
from cll_fakes import CALLER, DHA, JOHAR
from scripted_llm import text, tool

from cll_bot.adapters.livekit_agents.cll.prompts import common, shared
from cll_bot.adapters.livekit_agents.cll.prompts import doctor as wording


async def test_a_doctor_appointment_by_specialty_reads_the_doctors_with_fees_and_passes_it_on(make):
    doctor: Turns = [
        (
            "doctor ka appointment",
            [tool("start_doctor_appointment", doctor_or_specialty=""), text("Kaunsa doctor?")],
        ),
        ("gynae", [tool("choose_specialty", specialty="Gynaecology"), text("Kaunsi branch?")]),
        ("DHA", [tool("choose_branch", branch=DHA), text("Kaunsa doctor?")]),
        ("Sara Nawaz", [tool("choose_doctor", doctor="Dr. Sara Nawaz"), text("Aage bhej doon?")]),
        ("haan", [tool("confirm_doctor", caller_said="haan"), text("Number?")]),
        ("isi par", [tool("record_phone", phone=CALLER), text("Mareez ka naam?")]),
        ("Test Caller", [tool("record_patient", name="Test Caller"), text("Team call karegi.")]),
    ]
    conversation, said, chat, log, fakes = made(make, doctor)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    asked = outputs(log, "start_doctor_appointment")[0]
    assert "Do not read out the specialties" in asked
    # also one whose doctors are all on leave: the caller is told so, not asked again (2026-12-14)
    assert "The specialties, for the tool: Dermatology, General Physician, Gynaecology." in asked
    assert f"{DHA}, {JOHAR}" in outputs(log, "choose_specialty")[0]
    assert (
        "Dr. Asma Anwar (fee 3,000 rupees); Dr. Sara Nawaz (fee 2,500 rupees)"
        in outputs(log, "choose_branch")[0]
    )
    assert "fee 2,500 rupees" in outputs(log, "choose_doctor")[0]
    done = outputs(log, "record_patient")[0]
    assert "reference number 1042" in done and "30-MB DHA" in done
    # Each step gives an Urdu example with the call's own values
    assert common.example(wording.ASK_DOCTOR) in asked
    assert common.example(wording.ask_branch([DHA, JOHAR])) in outputs(log, "choose_specialty")[0]
    assert (
        "ہمارے پاس Dr. Asma Anwar (فیس 3,000 روپے)، Dr. Sara Nawaz (فیس 2,500 روپے) ہیں۔"
        in outputs(log, "choose_branch")[0]
    )
    assert "Dr. Sara Nawaz کی فیس 2,500 روپے ہے۔ کیا میں" in outputs(log, "choose_doctor")[0]
    assert common.example(shared.ask_phone(CALLER)) in outputs(log, "confirm_doctor")[0]  # the number first
    patient = outputs(log, "record_phone")[0]
    assert common.example(shared.ask_patient(wording.FOR_APPOINTMENT)) in patient
    assert "Other" not in patient  # the names on the number are not read out (the user, 2026-12-03)
    assert f"ریفرنس نمبر 1042 ہے۔ ہماری ٹیم آپ کو {CALLER} پر کال" in done
    job, _, data = fakes["requests"].saved[0]
    assert job == "doctor_appointment" and data["doctor"]["name"] == "Dr. Sara Nawaz"


async def test_a_doctor_on_leave_named_with_the_start_tool_asks_which_doctor_again(make):
    leave: Turns = [
        (
            "Sultan Anwar ka appointment",
            [tool("start_doctor_appointment", doctor_or_specialty="Sultan Anwar"), text("Chutti par hain.")],
        ),
        ("Kamran Butt", [tool("choose_doctor_by_name", name="Kamran Butt"), text("Aage barhun?")]),
    ]
    conversation, said, chat, log, _ = made(make, leave)

    await run(conversation, said, CALLER)

    assert chat.answers == []
    told = outputs(log, "start_doctor_appointment")[0]
    assert "Dr. Sultan Anwar is on leave" in told and "Ask which doctor they want to see" in told
    assert "Dr. Kamran Butt" in outputs(log, "choose_doctor_by_name")[0]  # its tool was offered


async def test_another_doctor_on_a_half_done_appointment_asks_the_go_ahead_again(make):
    doctor: Turns = [
        (
            "Kamran Butt ka appointment",
            [tool("start_doctor_appointment", doctor_or_specialty="Kamran Butt"), text("Aage barhun?")],
        ),
        ("haan", [tool("confirm_doctor", caller_said="haan"), text("Number?")]),
        (
            "nahi, Asma Anwar",
            [tool("start_doctor_appointment", doctor_or_specialty="Asma Anwar"), text("Aage barhun?")],
        ),
    ]
    conversation, said, _, log, _ = made(make, doctor)

    await run(conversation, said, CALLER)

    again = outputs(log, "start_doctor_appointment")[1]
    assert "Tell the caller about Dr. Asma Anwar" in again and "Ask whether to go ahead" in again
    form = last(log, "bot")["state"]["forms"]["doctor_appointment"]
    assert form["doctor"]["name"] == "Dr. Asma Anwar" and "go_ahead" not in form
