"""Whether a value was said by the caller (cll/heard.py): the user's own lines of 2026-12-10 and 11, and a
few said in other words (scripts/eval/variants.yaml)."""

from __future__ import annotations

import pytest

from cll_bot.adapters.livekit_agents.cll import heard

COMPLAINTS = [
    "mny phly register krwaya tha ab q nh h",
    "mny tw register krwaya tha isi number pr ab q nh h",
    "isi number pr tw pichly mahiny bhi test hua tha, record mein hona chahiye, q nh aa rha",
    "dekhein mny apki lab sy phly bhi kafi dafa test krwaye hain aur har dafa yahi number diya tha",
]


@pytest.mark.parametrize("line", COMPLAINTS)
def test_a_complaint_holds_no_age_and_no_gender(line: str):
    assert heard.age_missing([line], 0) and heard.gender_missing([line], "male")


@pytest.mark.parametrize(
    ("lines", "age", "gender"),
    [
        (["23 saal ka larka h"], 23, "male"),
        (["larki h 19 saal"], 19, "female"),
        (["lrka h pachees sal ka"], 25, "male"),  # a misspelling, and the age in words
        (["ladies patient h, pachas saal ki"], 50, "female"),
        (["mard", "23 saal"], 23, "male"),  # over two turns
        (["6 mahine ka beta"], 0, "male"),  # a baby
    ],
)
def test_an_age_and_gender_said_are_found(lines: list[str], age: int, gender: str):
    assert heard.age_missing(lines, age) is None and heard.gender_missing(lines, gender) is None


def test_an_age_must_be_the_one_said_in_digits_and_a_gender_the_one_said():
    assert heard.age_missing(["23 saal ka larka"], 32) == "the caller said 23, not 32"
    assert heard.gender_missing(["larki h 19 saal"], "male") == "the caller said female"


@pytest.mark.parametrize(
    ("line", "new"),
    [
        ("agr ismy kia tw 2 mrtba add ho jay ga app dsri booking me kro", True),
        ("nh ismy na kry ap new booking kry q ky mny ye booking itwar ko krwani h", True),
        ("nhi usmy add mt kro alg bkng kro", True),
        ("g han isi booking me add krdo", False),
        ("isi mein add kar dein, nayi booking nahi chahiye", False),  # a "no" right after it
        ("same booking me hi rakho bhai, alag nh chahiye", False),
    ],
)
def test_a_new_booking_asked_for(line: str, new: bool):
    assert heard.asks_new([line], offered=1) is new


def test_another_is_the_second_one_when_several_bookings_were_offered():
    assert heard.asks_new(["dusri wali"], offered=1) and not heard.asks_new(["dusri wali"], offered=2)


def test_a_reference_said_with_a_no_is_not_chosen():
    assert heard.names_word(["163 wali me hi daal dein"], "163")
    assert not heard.names_word(["nhi 163 me mat dalo"], "163")


CBC = ["Blood C/E (Complete, CBC)", "CBC Blood C/E for Dengue Patients", "Blood C/E e Peripheral Film/Smear"]
RBC = ["Total RBC", "RBC Morphology", "Washed RBC's Pack Cell"]


def test_an_option_is_chosen_by_its_own_words_an_ordinal_or_a_yes():
    assert heard.chose(["dengue wala"], CBC[1], CBC) and not heard.chose(["dengue wala"], CBC[0], CBC)
    assert not heard.chose(["dengue wala"], "Total RBC", RBC)  # an option of another question
    assert heard.chose(["total wala"], "Total RBC", RBC)
    assert heard.chose(["pehla wala"], CBC[0], CBC) and heard.chose(
        ["g han"], "Lipid Profile", ["Lipid Profile"]
    )
    assert not heard.chose(["jo apky pass save h"], "House 1 DHA", ["House 1 DHA", "Flat 2 Gulberg"])


def test_sounds_say_nothing():
    assert not heard.meaningful(heard.words(["hmm", "aaa"]))
    assert heard.meaningful(heard.words(["g"])) and heard.meaningful(heard.words(["03001234567"]))


def test_an_answer_to_change_is_named_by_its_words_or_its_value():
    assert not heard.names_detail(["g btay ab agy kya krna h"], "card")
    assert not heard.names_detail(["g han is hi pate pr"], "phone")
    assert heard.names_detail(["pata badalna hai"], "address")
    assert heard.names_detail(["nahi Usama nahi Haris ke liye"], "patient", ["usama", "kareem"])


def test_a_person_is_asked_for_or_agreed_to():
    assert not heard.asks_person(["g btay ab agy kya krna h"], offered=False)
    assert heard.asks_person(["kisi insaan se baat karwa dein"], offered=False)
    assert heard.asks_person(["g han"], offered=True)


def test_a_test_named_with_no_question_asks_nothing():
    assert not heard.asks_about(["mny total rbc ka"])
    assert heard.asks_about(["total rbc kis liye hota hai"]) and heard.asks_about(["lipid mein fasting?"])


@pytest.mark.parametrize(
    ("line", "yes"),
    [
        ("g han sub thk h", True),
        ("acha thk h confirm krdo", True),
        ("g agy baijhy meri tafseel", True),
        ("kya 2700 mein sab shamil hai?", False),  # a question
        ("nh ye sub thk nh h", False),
        ("haan theek hai, bas time change kar dein", False),  # a change
        ("hmm", False),
    ],
)
def test_a_clear_yes(line: str, yes: bool):
    assert heard.agrees([line]) is yes


def test_a_payment_said_and_a_question_about_a_discount():
    assert heard.pays_by(["cash"], "cash") and heard.pays_by(["card se kr dunga"], "card")
    assert not heard.pays_by(["card pr koi discount ho ga"], "card")
    assert not heard.pays_by(["cash"], "card")
