"""Text helpers shared by core and adapters."""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import SequenceMatcher

_TOKEN = re.compile(r"[^\W_]+")  # runs of letters or digits: "10:30 baje" -> 10, 30, baje
# Markdown a voice would read out or stumble on: a list mark or heading at a line's start, and emphasis
# marks anywhere. A dash inside the words ("10-Main Road", "03-4") stays.
_LIST_MARK = re.compile(r"^[ \t]*(?:[-*•]|\d{1,2}[.)]|#{1,6})[ \t]+", re.MULTILINE)
_EMPHASIS = re.compile(r"\*{1,3}|_{2,3}|`")
# Urdu's first person future shows the speaker's gender ("کر دوں گا", "بتاؤں گی"); the bot's voice may be a
# man's or a woman's, so it becomes the subjunctive, which fits both ("کر دوں").
_GENDERED_FUTURE = re.compile(r"(\w+[وؤ]ں) (?:گا|گی)(?!\w)")  # کروں گا, بتاؤں گی
# The first person present shows it too ("میں مدد کر سکتا ہوں", "دیکھ رہی ہوں", 2026-12-11): it becomes the
# lab's ہم, which fits both ("ہم مدد کر سکتے ہیں"), clause by clause
_CLAUSE = re.compile(r"[^۔؟!،\n]+[۔؟!،\n]?|[۔؟!،\n]")
_GENDERED_PRESENT = (
    (re.compile(r"(\w+)(?:تا|تی) ہوں(?!\w)"), r"\1تے ہیں"),  # سکتا ہوں, کرتی ہوں
    (re.compile(r"(?:رہا|رہی) ہوں(?!\w)"), "رہے ہیں"),
    (re.compile(r"(?:گیا|گئی) ہوں(?!\w)"), "گئے ہیں"),
)
_I = re.compile(r"^(\s*)میں(?=\s)")  # "میں" opening the clause is "I"; elsewhere it is mostly "in"


def spoken(text: str) -> str:
    """A reply as a voice should say it: no markdown, and no gender in the bot's Urdu about itself. The 4B
    model wrote '**مارز**', '-' lists and "میں اسے منسوخ کر دوں گا" though told not to (2026-11-23,
    2026-12-10)."""
    text = _GENDERED_FUTURE.sub(r"\1", _EMPHASIS.sub("", _LIST_MARK.sub("", text)))
    return "".join(_neutral(clause) for clause in _CLAUSE.findall(text))


def _neutral(clause: str) -> str:
    """A clause whose first person present shows a gender, said as the lab's ہم."""
    changed = 0
    for pattern, plural in _GENDERED_PRESENT:
        clause, count = pattern.subn(plural, clause)
        changed += count
    return _I.sub(r"\1ہم", clause) if changed else clause


def normalize(text: str) -> str:
    """Case- and spacing-insensitive form for comparing text ("Lipid  Profile " == "lipid profile")."""
    return " ".join(text.casefold().split())


def tokens(text: str) -> list[str]:
    """The words and numbers of `text`, normalized."""
    return _TOKEN.findall(normalize(text))


def closeness(word: str, other: str) -> float:
    """How alike two words are in spelling, 0..1 ("gulbarg" and "gulberg" about 0.86)."""
    return SequenceMatcher(None, word, other).ratio()


def option_scores(query: str, options: Sequence[str], word_match: float) -> list[float]:
    """How well `query` picks each option, 0..1: the share of the query's telling words in it.

    A word tells only when it appears in some option but not in all of them, so fillers
    ("gulberg wala") and words every option shares ("subah 10 baje" vs "subah 9 baje") do not
    count. Numbers always count and must match exactly; other words may differ in spelling up to
    `word_match` closeness ("gulbarg" fits "gulberg").
    """
    option_words = [set(tokens(option)) for option in options]
    shared = set.intersection(*option_words) if len(option_words) > 1 else set()

    def fits(word: str, words: set[str]) -> bool:
        if word.isdecimal():
            return word in words
        return any(closeness(word, other) >= word_match for other in words)

    telling = [
        word
        for word in dict.fromkeys(tokens(query))
        if not fits(word, shared) and (word.isdecimal() or any(fits(word, words) for words in option_words))
    ]
    if not telling:
        return [0.0] * len(options)
    return [sum(fits(word, words) for word in telling) / len(telling) for words in option_words]
