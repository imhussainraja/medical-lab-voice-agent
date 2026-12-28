"""Days, times and other values read from the caller's own words (cll/when.py, cll/heard.py; the
call-center test cases, 2026-12-14)."""

from __future__ import annotations

from datetime import date, time

import pytest

from cll_bot.adapters.livekit_agents.cll import heard
from cll_bot.adapters.livekit_agents.cll.services.caller import match_name
from cll_bot.adapters.livekit_agents.cll.when import day_said, times_said

MONDAY = date(2026, 12, 14)


@pytest.mark.parametrize(
    ("said", "day", "past"),
    [
        ("kal", date(2026, 12, 15), False),
        ("parson", date(2026, 12, 16), False),
        ("2 din pehle", date(2026, 12, 12), True),
        ("kal nahi parson, nahi nahi kal hi", date(2026, 12, 15), False),
        ("wednesday ko", date(2026, 12, 16), False),
        ("pichle jumma", date(2026, 12, 11), True),
        ("do din baad", date(2026, 12, 16), False),
        ("10 tareekh", date(2027, 1, 10), False),
        ("15 december", date(2026, 12, 15), False),
        ("agle saal 15 december", date(2027, 12, 15), False),
        ("15 january 2099", date(2099, 1, 15), False),
    ],
)
def test_a_day_is_read_from_the_callers_words(said: str, day: date, past: bool) -> None:
    found = day_said([said], MONDAY)
    assert found is not None and (found.day, found.past) == (day, past)


@pytest.mark.parametrize("said", ["agle hafte", "isi number pe", "kar do", "g btay ab agy kya krna h"])
def test_words_with_no_day_give_none(said: str) -> None:
    assert day_said([said], MONDAY) is None


@pytest.mark.parametrize(
    ("said", "times"),
    [
        ("gyarah bje", [time(11), time(23)]),
        ("subah 10 baje", [time(10)]),
        ("11:30 baje", [time(11, 30), time(23, 30)]),
        ("dopahar 1 baje", [time(13)]),
        ("raat 12:30 baje", [time(0, 30)]),
        ("raat 8 baje", [time(20)]),
        ("saarhe 10 subah", [time(10, 30)]),
        ("paune 4 shaam", [time(15, 45)]),
        ("kal", []),
        ("03001234567", []),
    ],
)
def test_a_time_is_read_from_the_callers_words(said: str, times: list[time]) -> None:
    assert times_said([said]) == times


def test_spoken_digits_and_a_number_cut_short_are_read_as_said() -> None:
    assert heard.digits_said(["zero teen zero zero ek do teen char panch chay saat"]) == "03001234567"
    assert heard.digits_said(["0300 1234567 likh do"]) == "03001234567"
    assert heard.digits_said(["0300123"]) == "0300123"


def test_a_name_spelt_otherwise_matches_by_its_sound_and_the_callers_spelling_is_kept() -> None:
    registered = ["Ali Raza", "Ayesha Raza"]
    assert match_name("Aisha", registered) == ["Ayesha Raza"]
    assert match_name("Hamza", registered) == []
    assert heard.as_said("Ali Raza", ["ali rza"]) == "Ali Rza"
    assert heard.as_said("Ali Raza", ["Ali"]) == "Ali"  # a last name the caller never said is left out


def test_a_hedged_yes_is_no_clear_yes() -> None:
    assert heard.agrees(["jee bilkul theek hai"])
    assert not heard.agrees(["theek hai shayad"])
    assert not heard.agrees(["theek hai lekin..."])


def test_a_place_in_a_list_and_a_yes_to_several_options() -> None:
    options = ["House 12, Johar Town, Lahore", "Flat 3, Model Town"]
    assert heard.chose(["dusra wala"], options[1], options)
    assert not heard.chose(["wohi purana address"], options[0], options)  # several: a yes picks none
    assert not heard.chose(["Lahore"], options[0], options)  # the city every address shares
    assert heard.position(["teesri", "wali"], 2) == heard.BEYOND


def test_easypaisa_is_no_card_and_a_test_taken_out_is_no_cancellation() -> None:
    assert heard.pays_other_way(["easypaisa / jazzcash"]) and not heard.pays_by(["easypaisa"], "card")
    assert not heard.asks_cancel(["CBC hata do"]) and heard.removes_from_booking(["CBC hata do"])
    assert heard.asks_cancel(["booking hata do"]) and heard.asks_cancel(["HS-1001 cancel karo"])


def test_a_test_must_be_named_in_the_callers_words() -> None:
    assert heard.names_test(["cbs"], "CBC") and heard.names_test(["vitamen d"], "Vitamin D")
    assert not heard.names_test(["khoon ka test"], "CBC")


def test_the_requests_named_in_one_line() -> None:
    named_by = {"doctor": {"doctor", "appointment"}, "cancel": heard.CANCEL, "home": {"ghar", "booking"}}
    said = ["Dr Ahmed Khan ka appointment aur ghar pe CBC bhi"]
    assert heard.requests_named(said, named_by) == ["doctor", "home"]
    assert heard.requests_named(["nahi pehle doctor wala khatam karo"], named_by) == ["doctor"]
