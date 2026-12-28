"""The day and the time the caller's own words give (the call-center test cases, 2026-12-14).

The 4B model turned "parson" into the day after it, "2 din pehle" into today, "kal nahi parson, nahi
nahi kal hi" into neither, and "gyarah bje" (11) into 9:00 AM. Days and times said in Roman Urdu follow
a few rules (a word for a day, "N din baad", a weekday, "N tareekh", an hour with the part of the day),
so code reads them, and a value the LLM gives that the words contradict is replaced by the words'.
Words that give no day or time this way (Urdu script, "agle mahine ke shuru mein") leave it to the LLM.

The last day or time said counts ("kal nahi parson ... kal hi"), unless a "no" follows it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, time, timedelta

from cll_bot.adapters.livekit_agents.cll.heard import NOT, words

# Days counted from today
NAMED_DAYS = {
    "aaj": 0, "aj": 0, "today": 0, "kal": 1, "kl": 1, "tomorrow": 1, "parson": 2, "parso": 2,
    "parsoon": 2, "parsun": 2, "parsu": 2, "prson": 2, "parsoun": 2,
}  # fmt: skip
WEEKDAYS: tuple[set[str], ...] = (
    {"monday", "peer", "pir", "somwar", "somvar"},
    {"tuesday", "mangal", "mangl", "mangalwar"},
    {"wednesday", "budh", "budhwar", "budhwaar"},
    {"thursday", "jumerat", "jumeraat", "jumarat", "jumairat"},
    {"friday", "juma", "jumma", "jummah", "jumah", "jumay", "jumme"},
    {"saturday", "hafta", "hafte", "haftay", "hafty", "sanichar"},
    {"sunday", "itwar", "itwaar", "itvar"},
)
# "hafta" is also "a week": "agle hafte" is next week, no weekday
WEEK_BEFORE = {"agle", "agla", "agly", "is", "iss", "pichle", "pichla", "pichly", "next", "this", "last"}
WEEK_WORDS = {"hafta", "hafte", "haftay", "hafty"}
PAST = {
    "pehle", "pehly", "phle", "phly", "pahle", "pichle", "pichla", "pichly", "pichli", "guzra", "guzre",
    "guzri", "guzray", "last", "ago", "beeta", "beete",
}  # fmt: skip
AFTER = {"baad", "bad", "bd", "after", "mein", "me", "main", "tak"}
DAYS_UNIT = {"din", "dino", "dinon", "days", "day"}
NEXT = {"agle", "agla", "agly", "aglay", "next"}
YEAR_WORDS = {"saal", "sal", "year"}
DATE_WORDS = {"tareekh", "tarikh", "tareek", "tarik", "tarekh", "date"}
MONTH_NAMES: tuple[set[str], ...] = (
    {"january", "jan", "janwari"}, {"february", "feb", "farwari"}, {"march"},
    {"april", "apr", "aprail"}, {"may", "mayi"}, {"june", "jun", "joon"},
    {"july", "jul", "jolai"}, {"august", "aug", "agast"}, {"september", "sep", "sept", "sitambar"},
    {"october", "oct", "aktubar"}, {"november", "nov", "nawambar"}, {"december", "dec", "disambar"},
)  # fmt: skip
# Numbers said as words, for days and hours ("do" and "no" are also common words: "do" only before a unit
# or "baje", "nau" never as "no")
NUMBERS = {
    "ek": 1, "aik": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3, "char": 4, "chaar": 4,
    "four": 4, "panch": 5, "paanch": 5, "five": 5, "chay": 6, "chhe": 6, "chhay": 6, "che": 6, "six": 6,
    "saat": 7, "sat": 7, "seven": 7, "aath": 8, "ath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10,
    "dus": 10, "ten": 10, "gyarah": 11, "gyara": 11, "giyarah": 11, "gyaara": 11, "eleven": 11,
    "barah": 12, "bara": 12, "baara": 12, "twelve": 12,
}  # fmt: skip
NEEDS_UNIT = {"do", "sat", "ath", "che"}  # a number only right before a unit or "baje"
HOUR_UNIT = {"baje", "bje", "bjy", "bajy", "bajay", "baj", "bajee", "oclock", "clock"}
HALF_PAST = {"saarhe", "sarhe", "sare", "sadhe", "sarhay", "saare"}  # saarhe 4: 4:30
QUARTER_PAST = {"sawa", "sava", "swa"}  # sawa 4: 4:15
QUARTER_TO = {"paune", "pone", "pony", "paunay"}  # paune 4: 3:45
ONE_THIRTY = {"dedh", "derh", "deirh"}
TWO_THIRTY = {"dhai", "dhaai", "dhaee", "dhae"}
MORNING = {"subah", "subha", "sobah", "subh", "morning", "am", "fajar", "savere", "sawere"}
NOON = {"dopahar", "dopehar", "dupehar", "dopahr", "dophr", "dopher", "afternoon", "zohar"}
EVENING = {"shaam", "sham", "shām", "evening", "asar", "pm"}
NIGHT = {"raat", "rat", "night", "raaat"}


@dataclass(frozen=True)
class DaySaid:
    day: date
    past: bool  # said as a day gone by ("2 din pehle", "pichle jumma")


def _number(said: Sequence[str], index: int) -> int | None:
    """The number at `index`: digits, or a number word ("do" only before a unit or "baje")."""
    word = said[index]
    if word.isdecimal():
        return int(word)
    value = NUMBERS.get(word)
    if value is None:
        return None
    following = said[index + 1] if index + 1 < len(said) else ""
    if word in NEEDS_UNIT and following not in DAYS_UNIT | HOUR_UNIT:
        return None
    return value


def _denied(said: Sequence[str], index: int) -> bool:
    """Whether a "no" follows the word at `index` within two words ("kal nahi, parson")."""
    return bool(NOT & set(said[index + 1 : index + 3]))


def day_said(lines: Sequence[str], today: date) -> DaySaid | None:
    """The last day the caller's words give, from `today`; None when they give none this way."""
    said = words(lines)
    found: DaySaid | None = None
    for index in range(len(said)):
        if _denied(said, index):
            continue
        before = set(said[max(0, index - 2) : index])
        after = set(said[index + 1 : index + 3])
        day = _day_at(said, index, today, before, after)
        if day is not None:
            found = day
    next_year = any(
        word in NEXT and said[index + 1 : index + 2] and said[index + 1] in YEAR_WORDS
        for index, word in enumerate(said)
    )
    if found and next_year and found.day.year == today.year:  # "agle saal 15 january"
        found = DaySaid(found.day.replace(year=today.year + 1), past=False)
    return found


def _day_at(
    said: Sequence[str], index: int, today: date, before: set[str], after: set[str]
) -> DaySaid | None:
    word = said[index]
    if word in NAMED_DAYS:
        if word in ("kal", "kl") and after & PAST | before & PAST:  # "guzra hua kal": yesterday
            return DaySaid(today - timedelta(days=1), past=True)
        return DaySaid(today + timedelta(days=NAMED_DAYS[word]), past=False)
    if word in DAYS_UNIT and index > 0 and (count := _number(said, index - 1)) is not None:
        if after & PAST:
            return DaySaid(today - timedelta(days=count), past=True)
        if after & AFTER:
            return DaySaid(today + timedelta(days=count), past=False)
        return None
    for weekday, names in enumerate(WEEKDAYS):
        if word not in names or (word in WEEK_WORDS and before & WEEK_BEFORE - PAST and not after & PAST):
            continue
        if before & PAST or after & PAST:
            back = (today.weekday() - weekday) % 7 or 7
            return DaySaid(today - timedelta(days=back), past=True)
        return DaySaid(today + timedelta(days=(weekday - today.weekday()) % 7), past=False)
    number = _number(said, index) if word.isdecimal() else None
    if number is not None and 1 <= number <= 31:
        following = said[index + 1] if index + 1 < len(said) else ""
        month = next((m for m, names in enumerate(MONTH_NAMES, 1) if following in names), None)
        if month is not None:
            year = said[index + 2] if index + 2 < len(said) else ""
            if year.isdecimal() and len(year) == 4 and int(year) >= today.year:  # "15 january 2099"
                try:
                    return DaySaid(date(int(year), month, number), past=False)
                except ValueError:
                    return None
            return _dated(today, number, month)
        if following in DATE_WORDS:
            return _dated(today, number, None)
    return None


def _dated(today: date, number: int, month: int | None) -> DaySaid | None:
    """The day `number` of `month` (this month when None), this year or, once past, the next."""
    month = month or today.month
    try:
        day = date(today.year, month, number)
    except ValueError:
        return None
    if day < today:
        try:
            day = date(today.year + 1, month, number) if month != today.month else _next_month(day)
        except ValueError:
            return None
    return DaySaid(day, past=False)


def _next_month(day: date) -> date:
    return date(day.year + (day.month == 12), day.month % 12 + 1, day.day)


def times_said(lines: Sequence[str]) -> list[time]:
    """The clock times the caller's last time gives: one with the part of the day ("subah 10 baje",
    "raat 2 baje") or both halves of the day without it ("gyarah baje": 11 AM or 11 PM); none when they
    say no hour."""
    said = words(lines)
    found: list[time] = []
    for index in range(len(said)):
        if _denied(said, index):
            continue
        at = _time_at(said, index)
        if at is not None:
            found = at
    return found


def _time_at(said: Sequence[str], index: int) -> list[time] | None:
    word = said[index]
    following = said[index + 1] if index + 1 < len(said) else ""
    if word in ONE_THIRTY | TWO_THIRTY:
        hour, minute = (1, 30) if word in ONE_THIRTY else (2, 30)
    else:
        hour = _number(said, index)
        if hour is None or not 0 <= hour <= 23:
            return None
        before = said[index - 1] if index else ""
        minute = 0
        if following.isdecimal() and len(following) == 2 and int(following) < 60:
            minute = int(following)
        elif before in HALF_PAST:
            minute = 30
        elif before in QUARTER_PAST:
            minute = 15
        elif before in QUARTER_TO:
            hour, minute = (hour - 1) % 12 or 12, 45
        # a bare number counts as an hour only with "baje", a part of the day or minutes
        near = set(said[max(0, index - 2) : index + 3])
        if not (near & (HOUR_UNIT | MORNING | NOON | EVENING | NIGHT) or minute or before in HALF_PAST):
            return None
    if hour > 12:
        return [time(hour, minute)]
    near = set(said[max(0, index - 3) : index + 4])
    hour = hour % 12  # 12 is the 0 of its half
    if near & MORNING and "pm" not in near:
        return [time(hour, minute)]
    if near & NOON:
        return [time(hour + 12 if hour < 6 or hour == 0 else hour, minute)]
    if near & EVENING:
        return [time(hour + 12, minute)]
    if near & NIGHT:
        return [time(hour if hour < 5 else hour + 12, minute)]
    return [time(hour, minute), time(hour + 12, minute)]
