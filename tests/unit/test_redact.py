from __future__ import annotations

import pytest

from cll_bot.core.redact import NUMBER_MASK, PRIVATE_MASK, redact


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("mera number 03001234567 hai", f"mera number {NUMBER_MASK} hai"),
        ("0300 123 4567", NUMBER_MASK),
        ("0300-1234567", NUMBER_MASK),
        ("رابطہ نمبر 03001234567 ہے", f"رابطہ نمبر {NUMBER_MASK} ہے"),
        ("reference 1042, subah 10:30 baje", "reference 1042, subah 10:30 baje"),  # short numbers stay
    ],
)
def test_long_digit_runs_are_masked(text: str, masked: str):
    assert redact(text, [], min_digits=7) == masked


def test_private_values_are_masked_anywhere_in_nested_data():
    data = {
        "text": "huzaifa ke liye, House 1 DHA se",
        "slots": {"patient_name": {"id": "3", "name": "Huzaifa"}, "tests": [{"name": "CBC"}]},
        "spoken": ["حذیفہ کے لیے"],
        "count": 2,
    }

    masked = redact(data, ["Huzaifa", "House 1 DHA", "حذیفہ"], min_digits=7)

    assert masked == {
        "text": f"{PRIVATE_MASK} ke liye, {PRIVATE_MASK} se",
        "slots": {"patient_name": {"id": "3", "name": PRIVATE_MASK}, "tests": [{"name": "CBC"}]},
        "spoken": [f"{PRIVATE_MASK} کے لیے"],
        "count": 2,
    }


def test_the_longest_value_is_masked_whole_and_single_letters_are_ignored():
    assert redact("Hafiz Huzaifa aur a", ["Huzaifa", "Hafiz Huzaifa", "a"], 7) == f"{PRIVATE_MASK} aur a"
