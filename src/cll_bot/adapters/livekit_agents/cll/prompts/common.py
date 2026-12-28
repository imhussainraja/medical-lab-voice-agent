"""CLL's instructions and wording that every job uses (the user, 2026-11-20: the caller speaks Roman
Urdu, the bot answers in Urdu script).

The instructions and the tools' results are in English, which the small model follows best; only its
replies are in Urdu. Values go to the tools in English letters, as the caller said them.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time

from cll_bot.core.models import ResolveResult, ResolveStatus


def lab(offered: list[str]) -> str:
    """Who the bot is and what callers phone for (the user, 2026-11-24): with only "receptionist" the
    model asked "do you need to take a sample?" and greeted twice."""
    return (
        "You are the help desk of Anonymous Lab (in Urdu: اینونیمس لیب), a medical laboratory in Lahore, "
        "Pakistan, answering the lab's phone as its warm, polite and helpful representative (نمائندہ). "
        f"Callers phone for {either(offered)}."
    )  # the persona (the user, 2026-11-26): replies sounded like a form, not a kind person


def either(items: list[str]) -> str:
    """'a, b or c'."""
    return " or ".join(filter(None, [", ".join(items[:-1]), *items[-1:]]))


# The voice may be a man's or a woman's (the user, 2026-11-26): the bot's Urdu about itself must fit both.
# The gendered forms are named without ہوں so that the wording test (no gendered first person) passes.
# Its examples neither ask a step's question nor claim that something was done: with 'میں نے نوٹ کر
# لیا ہے', 'آپ کی بکنگ ہو گئی ہے' and a name question as examples, the model pressed no tool in a whole
# call and kept saying "noted" (2026-11-26).
NEUTRAL = (
    "The voice may be a man's or a woman's, so never show your own gender: about yourself, never use "
    "کرتا/کرتی, رہا/رہی or گا/گی; speak as ہم (the lab), or use forms that fit both, e.g. 'میں آپ کی کیا "
    "مدد کروں؟', 'معذرت، ذرا دوبارہ بتا دیجیے'."
)
# The instructions' wording was cut short on 2026-11-26 (LiveKit Academy aims at about 300 words); each
# rule born of a mistake seen on the Space is kept.
# The rule the 4B model broke most (no tool, then "noted"), on its own at the top and again at the end,
# where a model heeds most; it was a clause inside MANNER until 2026-12-02. Short answers are named: the
# model took "g isi address pr a jay" and "nh" as too unclear for a tool.
TOOL_FIRST = (
    "Most important: when you have asked the caller a question and they answer it, in any words or "
    "spelling, even very short ('g', 'nh', 'isi wala'), call that question's tool first, before you say "
    "anything. The tool keeps the answer and says what to ask next; without it nothing is kept."
)
MANNER = (
    "Speak like a kind person at the lab's front desk, using آپ and your own words. When you speak, after "
    "the tool, be warm: a short acknowledgement (جی، جی بہتر، "
    "شکریہ) and a gentle ask (بتا دیجیے، فرمائیے، ضرور), the way the tools' examples do. The caller has "
    "already been welcomed: do not greet again; if "
    "they ask how you are, thank them and offer help, e.g. 'الحمدللہ، پوچھنے کا شکریہ۔ بتائیے، میں آپ کی "
    "کیا مدد کروں؟'. "
    f"{NEUTRAL} Ask about tests as ٹیسٹ کروانا; say نمونہ (sample; ٹیسٹ کا نمونہ, not ٹیسٹ کی نمونہ) only "
    "when telling that the lab's staff will take it. Urdu words: بکنگ (booking), مریض (patient), موبائل "
    "نمبر (mobile number), پتہ (address), اپوائنٹمنٹ (appointment), ڈاکٹر (doctor)."
)  # the user, 2026-11-26: warm and polite, like a real person, not "آپ کا نام کیا ہے؟"
WEEKDAYS = ["پیر", "منگل", "بدھ", "جمعرات", "جمعہ", "ہفتہ", "اتوار"]  # Monday first, as date.weekday()
MONTHS = [
    "جنوری",
    "فروری",
    "مارچ",
    "اپریل",
    "مئی",
    "جون",
    "جولائی",
    "اگست",
    "ستمبر",
    "اکتوبر",
    "نومبر",
    "دسمبر",
]
URDU = (
    "The caller speaks Roman Urdu, sometimes with English words. Always reply in Urdu script as written in "
    "Pakistan (e.g. 'آپ کا نام کیا ہے؟'), never in Hindi (Devanagari) letters, Roman Urdu or English, though "
    "these instructions are in English. Write names of people, doctors and places in Urdu letters as "
    "spoken, but test names as the tools give them, and tool values in English letters, as the caller said "
    "them."
)  # the first runs greeted in Devanagari (2026-11-20); test names in Urdu letters came out garbled
# ("ڈینگjú", "پیرافرمیل سمئر", 2026-12-10), and the steps' examples give them in English letters
# The user, 2026-11-26: a doctor's timing '10:00 AM to 12:00 PM' was said '10 بجے سے 12 بجے تک'. Taught
# through the prompt (the user's choice), not turned into Urdu by code as the home visit times are.
TIMES = (
    "Whenever you say a clock time in Urdu, always say the part of the day before it: صبح (4 AM to noon), "
    "دوپہر (noon to 4 PM), شام (4 to 7 PM), رات (7 PM to 4 AM); turn AM and PM into these words, never "
    "drop them. E.g. 10 AM is 'صبح 10 بجے', 2 PM is 'دوپہر 2 بجے', 5 PM is 'شام 5 بجے', 8 PM is "
    "'رات 8 بجے'."
)  # one example per part (2026-11-26): with two ranges, 4 PM was said دوپہر; with a third range in شام,
# 8 to 10 PM became شام
SHORT = (
    "Keep every reply short: at most two short sentences (about 25 words) and one question, without "
    "repeating the caller."
)  # the user, 2026-11-23: replies were too long; said at the top and again at the end of the instructions.
# 2026-11-26: room for a polite word (about 20 words had cut جی and شکریہ)
SPOKEN = (
    "Your replies are spoken on a phone call: never use markdown, bullet points, numbered lists, - or *, "
    "or emoji."
)  # replies on the Space came with '-' lists, which a voice reads out or pauses on (2026-11-23)
# The user, 2026-12-10: what the bot has no data for, it says plainly it does not know. Asked "which
# discount cards are there?", the model made up "only for regular patients"; asked "is there a discount
# on card?", it pressed choose_payment('card') and never answered.
NOT_KNOWN_URDU = "معذرت، اس بارے میں میرے پاس معلومات نہیں ہیں۔"
NOT_KNOWN = (
    "When the caller asks something no tool's result in this call tells (e.g. which discount cards there "
    "are, a discount for paying by card, a rule, a service or a price not given), say plainly that you do "
    f"not have this information, e.g. '{NOT_KNOWN_URDU}', and ask the current question again; never answer "
    "it from your own knowledge or a guess."
)
GUARDRAILS = (
    f"{NOT_KNOWN} Give prices, days, times or other details only when a tool's result says to. Never give "
    "medical advice, and never explain a test or a health matter from your own knowledge. Never say that "
    "something is booked, saved, noted or passed on before a tool says so. Fill a tool only with what the "
    "caller said in this call, never a guess or something you made up (a name, number, address, reference, "
    "date or time): a start tool takes what the caller said while asking for the request, a step's tool "
    "their answer to its question. Ask only what the last tool's result asks; never ask for a detail "
    "yourself (a name, number, address, day or time): the tools ask for each one when it is needed. When "
    "nothing with a meaning came through (noise, cut off, a sound alone), call off_script with kind "
    "'unclear'; when they will not give what was asked, off_script with kind 'refuses'; when they did not "
    "understand you, off_script with kind 'confused'; when they ask something no tool answers, off_script "
    "with kind 'question'; any answer, however short, goes to the question's tool, which checks it and "
    "says if it must be asked again."
)  # 2026-11-24: the model took gibberish as yes to the offered number, and "I want to give a new address"
# as the address said earlier; 2026-11-26: it explained RBC and CBC itself (prompts/info.py), and in a
# doctor appointment after a home sampling it asked for name, number and address itself, with no tool;
# 2026-11-27: told an address, it pressed no tool and said "پتہ محفوظ کر لیا گیا ہے"; 2026-12-01: it made
# up a reference. 2026-12-02: "never from earlier words" clashed with the start tools, which take what the
# caller said before the steps, and "if their words are unclear, ask again" let it skip a step's tool
# on short answers ("g isi address pr a jay", "nh"): the code checks every value, so the tool decides.
# 2026-12-10: replies that answer nothing asked go to their own tool (cll/off_script.py), which counts them.
# A negative turns the words around (the user's tests, 2026-12-10): told "ghr pr test nh krwana" the 4B
# model started a home sampling (3 of 3), and "rehne dein, test nahi karwana" to the number question
# saved the number. A rule about the language, not a list of phrases.
NEGATIVE = (
    "In Roman Urdu, nahi, nh, na and mat turn the words around: 'ghar pe test nh krwana' means they do not "
    "want a home test, 'naam nahi batana' that they will not say the name. Never start or go on with what "
    "the caller said they do not want."
)
# In the user's chat (2026-12-10), asked "ab mere kitny test add h" and "g btay ab agy kya krna h" at the
# day step, the model answered and asked "anything else?", then said "اب آپ کی بکنگ مکمل ہو گئی ہے"
# with no day chosen; told "mjhy apki smjh nh ai", it said it could not hear (off_script).
ASIDE = (
    "When the caller asks what is in their request so far or what comes next, call request_so_far. When they "
    "ask something else in the middle of a step, answer briefly from the tools' results and then ask the "
    "current question again. Never say a booking is made, saved or cancelled unless the last tool's result "
    "says so."
)


# When the first answer to the caller's words calls no tool, the LLM is asked once more with these
# (form_agent.py llm_node, 2026-12-11): the 9B model with thinking off called a tool in 1 turn of 9, and
# both models answered steps themselves and said "noted".
def no_tool_at_step(tools: str, others: str = "") -> str:
    """A question is open and the caller replied; `tools` take its answer, `others` are the request's
    other tools on offer (e.g. add_tests)."""
    also = f" For what they ask about the request itself, its own tools: {others}." if others else ""
    return (
        "Check your answer: the caller has replied to the question you asked, and you called no tool. If "
        f"their words answer it, in any words or spelling, even very short, call {tools} now: nothing is "
        f"kept without it.{also} If they asked about a test, call test_info; what is in their request so "
        "far, request_so_far; to change an earlier answer, change_detail; if they no longer want the "
        "request, stop_request; for another kind of request, its start tool. If nothing with a meaning came "
        "through, they will not say it, they did not understand you, or they asked something no tool "
        "answers, call off_script. Never fill a tool with words that are not its answer. Answer only with "
        "the tool call."
    )


def no_tool_at_start(asks: str) -> str:
    """No request is open; `asks` names each request and its start tool."""
    return (
        f"Check your answer: you called no tool. If the caller asks, in any words, for {asks}, call that "
        "start tool now with what they said (with no test or doctor named yet, too), never for what they "
        "said they do not want: the tool asks every detail in the right order, so never ask one (a test, a "
        "name, a number) yourself first. If they say they need nothing more, call end_call. Otherwise "
        "answer without a tool."
    )


# Said when a request is dropped: the model said "بکنگ منسوخ کر دی گئی ہے" of a booking never made
DROPPED = "جی، کوئی بات نہیں، ہم اسے یہیں روک دیتے ہیں، اس میں کچھ محفوظ نہیں ہوا۔"
END_INSTRUCTIONS = (
    "Thank the caller warmly and say goodbye, in Urdu, "
    "e.g. 'اینونیمس لیب کو کال کرنے کا بہت شکریہ۔ اللہ حافظ۔'"
)
# Said as it is, without the LLM: asked to greet with its tools on, the 4B model pressed transfer_to_human
# and end_call six times and said nothing (2026-11-24).
WELCOME = "السلام علیکم، اینونیمس لیب میں خوش آمدید۔ بتائیے، میں آپ کی کیا مدد کروں؟"

# Urdu parts of the day, each until (not including) an hour: 'رات 12:30 بجے', 'صبح 6 بجے'.
PARTS_OF_DAY = ((4, "رات"), (12, "صبح"), (16, "دوپہر"), (19, "شام"), (24, "رات"))
CLOCK_FORMATS = ("%I:%M %p", "%I %p", "%H:%M")


def example(urdu: str) -> str:
    """An Urdu example of what to say, after a step's instruction in English (the user, 2026-11-24). The
    model says the examples nearly word for word, so they set its manner: warm and gender-neutral."""
    return f"Say it kindly, e.g. '{urdu}'"


def no_tool_named(wanted: str, start_tool: str) -> str:
    """No request is open and the caller's words ask for one: its start tool."""
    return (
        f"Check your answer: you called no tool. The caller's words seem to ask for {wanted}: unless they "
        f"say they do not want it, call {start_tool} now, before you say anything, with what they said; "
        "never ask its questions yourself."
    )


def said_already(lines: list[str], tools: str) -> str:
    """For a step asked right after a request started or an answer changed: the caller's words that may
    already answer it."""
    quoted = " and ".join(f'"{line}"' for line in lines)
    return (
        f"The caller already said {quoted}. If those words answer this question, call {tools} with that "
        "now, before you say anything, and do not ask it; if they do not, ask it."
    )


# A reply that came mostly in English letters, asked for again (form_agent.py, _reply_nudge)
URDU_AGAIN = (
    "Your reply was in English letters. Say it again to the caller in Urdu script, briefly, in your own "
    "warm words; never read out a tool's English text. Names, tests and numbers may stay in English letters."
)
_URDU_LETTER = re.compile(r"[؀-ۿ]")
_LATIN_LETTER = re.compile(r"[A-Za-z]")


ENGLISH_READ_OUT = 60  # English letters in a reply that tell a text was read out, not a name or a test


def mostly_latin(reply: str) -> bool:
    """Whether a reply is a text in English letters: many of them, more than Urdu ones (names and tests in
    English letters inside an Urdu reply, or a short word, do not make it so)."""
    latin = len(_LATIN_LETTER.findall(reply))
    return latin >= ENGLISH_READ_OUT and latin > len(_URDU_LETTER.findall(reply))


def spoken_day(day: date | str) -> str:
    """'Saturday (ہفتہ), 21 November': the Urdu weekday keeps the small model from mistranslating it."""
    day = date.fromisoformat(day) if isinstance(day, str) else day
    return f"{day:%A} ({WEEKDAYS[day.weekday()]}), {day.day} {day:%B}"


def urdu_day(day: date | str) -> str:
    """'جمعرات 26 نومبر'."""
    day = date.fromisoformat(day) if isinstance(day, str) else day
    return f"{WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]}"


def spoken_time(at: time) -> str:
    """'10:30 AM'."""
    return f"{at:%I:%M %p}".lstrip("0")


def urdu_time(at: time) -> str:
    """'رات 12:30 بجے', 'دوپہر 2 بجے': the small model mistranslated clock times and dropped AM and PM
    (2026-11-24)."""
    part = next(word for until, word in PARTS_OF_DAY if at.hour < until)
    hour = at.hour % 12 or 12
    clock = f"{hour}:{at.minute:02d}" if at.minute else str(hour)
    return f"{part} {clock} بجے"


def clock(text: str) -> time | None:
    """'1:00 PM', '1 pm' or '13:00' as a time; None when the text is no time."""
    for pattern in CLOCK_FORMATS:
        try:
            return datetime.strptime(text.strip().upper(), pattern).time()
        except ValueError:
            continue
    return None


def rupees(amount: object) -> str:
    """'900 rupees'; empty when the data has no amount."""
    text = price(amount)
    return f"{text} rupees" if text else ""


def price(amount: object) -> str:
    """The stored amount ('2,500'); empty when the data has none or 0."""
    text = given(amount)
    return "" if text == "0" else text


def amount(text: object) -> int | None:
    """'2,700' -> 2700; None when the text is not a whole number."""
    digits = str(text or "").replace(",", "").strip()
    return int(digits) if digits.isdigit() else None


def given(value: object) -> str:
    """The stored text, empty for the data's placeholders ("—", "-")."""
    text = str(value or "").strip()
    return "" if text in ("—", "-") else text


OPTION_NOUNS = {"test": "ٹیسٹ", "doctor": "ڈاکٹر"}  # what resolve_note asks about, in Urdu


def resolve_note(found: ResolveResult, what: str, said: str, tool: str) -> str | None:
    """What to ask when the caller's words match no single item; None when one item is clear."""
    if found.status == ResolveStatus.NONE or not found.candidates:
        return f"No {what} called '{said}' was found; tell the caller and ask for the name again."
    if found.status == ResolveStatus.AMBIGUOUS:
        names = [candidate.name for candidate in found.candidates]
        # With no example, the CBC options came out in made-up Urdu letters ("ڈینگjú", 2026-12-10)
        named = "، ".join(names[:-1]) + f" اور {names[-1]}"
        urdu = f"جی، اس نام کے کئی {OPTION_NOUNS.get(what, '')} ہیں: {named}۔ آپ کون سا چاہیں گے؟"
        return f"'{said}' could be one of: {'; '.join(names)}. Ask which one they mean. {example(urdu)}"
    if found.status == ResolveStatus.CONFIRM:
        return (
            f"Ask the caller if they mean {found.candidates[0].name}; if they do, call {tool} with that name."
        )
    return None
