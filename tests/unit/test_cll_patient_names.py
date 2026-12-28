"""Matching the patient's name said with the names on the number (the user, 2026-12-03)."""

from __future__ import annotations

import pytest

from cll_bot.adapters.livekit_agents.cll.services.caller import is_full_name, match_name

ON_NUMBER = ["Ali Raza", "Hamza Khan", "Sara"]


@pytest.mark.parametrize(
    ("said", "matching"),
    [
        ("Ali Raza", ["Ali Raza"]),
        ("  ali   RAZA ", ["Ali Raza"]),  # case and spacing aside
        ("hamza", ["Hamza Khan"]),  # a part of a name
        ("Raza", ["Ali Raza"]),  # the last name alone
        ("Aly Raza", ["Ali Raza"]),  # a close spelling
        ("Hamxa", ["Hamza Khan"]),
        ("Sarah", ["Sara"]),
        ("Bilal", []),  # nothing near: a new patient, or the name said again
        ("Ali Hassan", []),  # one word near, the other not
        ("Amir", []),
        ("...", []),
    ],
)
def test_the_names_a_name_said_can_mean(said: str, matching: list[str]):
    assert match_name(said, ON_NUMBER) == matching


def test_a_part_of_several_names_matches_them_all_closest_first():
    # "usama" with Usama and Usama Kareem on the number: both are read out and the caller chooses
    assert match_name("usama", ["Usama Kareem", "Haris Ali", "Usama"]) == ["Usama", "Usama Kareem"]
    assert match_name("Ali", ["Ali Khan", "Ali Raza"]) == ["Ali Khan", "Ali Raza"]


def test_the_full_name_said_matches_only_itself_when_no_other_takes_in_every_word():
    # "Usama Kareem" with Usama on the number too: "Kareem" is in no other name, so it is taken
    assert match_name("Usama Kareem", ["Usama", "Usama Kareem"]) == ["Usama Kareem"]
    assert is_full_name("usama  kareem", "Usama Kareem") and not is_full_name("usama", "Usama Kareem")


def test_with_no_patient_on_the_number_nothing_matches():
    assert match_name("Ali", []) == []
