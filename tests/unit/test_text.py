from __future__ import annotations

import pytest

from cll_bot.core.text import normalize, option_scores, spoken, tokens


def test_spoken_drops_markdown_but_keeps_dashes_inside_words():
    assert spoken("جی، نام **مارز** لکھ دوں؟") == "جی، نام مارز لکھ دوں؟"
    assert spoken("یہ ٹیسٹ:\n- CBC\n2. Blood C/E\n## نوٹ") == "یہ ٹیسٹ:\nCBC\nBlood C/E\nنوٹ"
    assert spoken("10-Main Road، صبح 10 بجے") == "10-Main Road، صبح 10 بجے"


def test_spoken_drops_the_bots_gender_but_not_others():
    assert spoken("میں اسے منسوخ کر دوں گا۔") == "میں اسے منسوخ کر دوں۔"
    assert spoken("میں بتاؤں گی") == "میں بتاؤں"
    assert spoken("ہمارا عملہ آئے گا، آپ کریں گے") == "ہمارا عملہ آئے گا، آپ کریں گے"


def test_spoken_makes_the_bots_present_tense_the_labs_we():
    # 2026-12-11: "میں ... کر سکتا ہوں" (a man's form) came on the 4B model
    assert spoken("جی، میں آپ کی مدد کر سکتا ہوں۔") == "جی، ہم آپ کی مدد کر سکتے ہیں۔"
    assert spoken("میں آپ کی کیا مدد کر سکتی ہوں؟") == "ہم آپ کی کیا مدد کر سکتے ہیں؟"
    assert spoken("جی بالکل، میں دیکھ رہی ہوں۔") == "جی بالکل، ہم دیکھ رہے ہیں۔"
    assert spoken("میں سمجھ گیا ہوں") == "ہم سمجھ گئے ہیں"
    # "میں" as "in", and others' present tense, stay
    assert spoken("لاہور میں ٹیسٹ ہوتا ہے۔ ہم آتے ہیں۔") == "لاہور میں ٹیسٹ ہوتا ہے۔ ہم آتے ہیں۔"


def test_normalize_ignores_case_and_spacing():
    assert normalize("  Lipid   PROFILE ") == "lipid profile"


def test_tokens_split_words_and_numbers():
    assert tokens("Subah 10:30 Baje") == ["subah", "10", "30", "baje"]


@pytest.mark.parametrize(
    ("query", "options", "scores"),
    [
        ("10 baje", ["subah 9 baje", "subah 10 baje"], [0.0, 1.0]),
        ("raat 11 baje", ["subah 9 baje", "subah 10 baje"], [0.0, 0.0]),
        ("gulberg wala", ["House 1 DHA", "Flat 2 Gulberg"], [0.0, 1.0]),
        ("gulbarg", ["House 1 DHA", "Flat 2 Gulberg"], [0.0, 1.0]),
        ("DHA", ["House 1 DHA"], [1.0]),
        ("test caller", ["Test Caller", "Other Patient"], [1.0, 0.0]),
        ("naya mareez", ["Test Caller", "Other Patient"], [0.0, 0.0]),
        ("dha 2", ["House 1 DHA", "Flat 2 Gulberg"], [0.5, 0.5]),
    ],
)
def test_option_scores(query: str, options: list[str], scores: list[float]):
    assert option_scores(query, options, word_match=0.8) == scores
