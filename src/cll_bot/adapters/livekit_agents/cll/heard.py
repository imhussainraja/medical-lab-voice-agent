"""Whether a value a tool got was said by the caller (the user, 2026-12-11: "mistakes must not come again").

The small models fill tools with values the caller never said: a new patient registered as "0 years, male"
after "mny phly register krwaya tha ab q nh h" (a complaint), "Total RBC" chosen for a test still to be
asked about, an open booking chosen after "dsri booking me kro". A tool that writes to the lab's data or
takes a choice checks its value against the caller's own words (CallState.heard, since the question was
asked) and, when they do not hold it, asks again instead.

Speech-to-text writes Roman Urdu as said, often misspelt ("gaaino kolejs", "not karne"), so words match by
closeness, and a check that cannot tell lets the value through: only values the words plainly do not hold
are refused.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence

from cll_bot.core.text import closeness, option_scores, tokens

# How close a word said must be to a listed one: "lrka" and "larka" 0.89; "test" and "tees" (0.75) are not
NEAR = 0.8
# How close a word said must be to a word of a test's name ("cbs" and "cbc" 0.67), and the words that name
# no test by themselves
TEST_NEAR = 0.65
TEST_WORDS = {"test", "tests", "tst", "ka", "ki", "ke", "wala", "wali", "karwana", "krwana", "hai", "h"}
# How close a word said must be to the model's word to be its spelling ("rza" and "raza" 0.86)
SPELLING = 0.7
# A word that agrees, or points at what was just offered
YES = {
    "g", "ji", "jee", "gee", "han", "haan", "haa", "hn", "ha", "ok", "okay", "theek", "thik", "thk",
    "sahi", "bilkul", "zaroor", "zarur", "yes", "yeah", "done", "isi", "isy", "yahi", "yehi", "wohi",
    "wahi", "usi", "same",
}  # fmt: skip
# Agreeing to what was offered, beyond the words of YES ("likh do", "note kar lo", "rakh lo")
AGREE = {
    "likh", "likho", "lkh", "note", "not", "rakh", "rakho", "rakhein", "chalega", "chalay", "theek", "thk",
    "is", "es", "issi", "issy", "yhi", "yahi", "number",
}  # fmt: skip
# Which of the options read out, by its place: the first is 0, the last -1
POSITIONS = {
    **dict.fromkeys(("pehla", "pehli", "pehle", "phla", "phli", "phly", "first", "upar", "uppar"), 0),
    **dict.fromkeys(("doosra", "dusra", "dosra", "doosri", "dusri", "dosri", "dsri", "second"), 1),
    **dict.fromkeys(("teesra", "tesra", "teesri", "tesri", "third"), 2),
    **dict.fromkeys(("chautha", "chotha", "chauthi", "chothi", "fourth"), 3),
    **dict.fromkeys(("panchwa", "panchwan", "panchwi", "fifth"), 4),
    **dict.fromkeys(("aakhri", "akhri", "last", "neeche", "niche"), -1),
}
ORDINALS = set(POSITIONS)
BEYOND = -1  # position(): a place past the options read out
# A new, separate booking rather than one already made ("nai" is left out: it is also "nahi"). "dusri"
# (another) is also "the second one", so it counts only when one booking was offered.
NEW = {
    "new", "nayi", "naya", "nya", "nyi", "naye", "nye", "alag", "alg", "separate", "seperate", "another",
    "other", "fresh",
}  # fmt: skip
ANOTHER = {"dusri", "doosri", "dosri", "dsri", "dusra", "doosra", "dosra"}
NOT = {"nahi", "nhi", "nh", "na", "mat", "nai", "no"}
# Sounds and fillers that say nothing (the speech-to-text writes noise as these)
FILLERS = {"hmm", "hm", "hmmm", "uh", "uhh", "um", "umm", "aa", "aaa", "ah", "ahh", "oh", "ohh", "eh"}
MALE = {
    "larka", "ladka", "larke", "ladke", "mard", "male", "mail", "man", "boy", "beta", "bete", "bhai",
    "abbu", "abu", "abba", "walid", "father", "papa", "dada", "nana", "chacha", "mamu", "mamoon", "taya",
    "husband", "shohar", "shauhar", "sahab", "sahib", "gents", "admi", "aadmi", "son", "brother", "uncle",
}  # fmt: skip
FEMALE = {
    "larki", "ladki", "aurat", "orat", "khatoon", "khatun", "female", "woman", "girl", "lady", "beti",
    "behan", "behen", "bahen", "ammi", "ami", "amma", "walida", "mother", "dadi", "nani", "chachi", "mami",
    "phuphi", "khala", "bhabhi", "wife", "biwi", "begum", "sahiba", "baji", "aapi", "daughter", "sister",
    "aunty", "madam", "ladies",
}  # fmt: skip
URDU_MALE = {"لڑکا", "مرد", "بیٹا", "بھائی", "والد", "ابو", "شوہر"}
URDU_FEMALE = {"لڑکی", "عورت", "خاتون", "بیٹی", "بہن", "والدہ", "امی", "بیوی"}
# Digits said one by one ("zero teen zero zero ..."), for a phone number
DIGIT_WORDS = {
    **dict.fromkeys(("zero", "sifr", "sifar", "sefar"), "0"), **dict.fromkeys(("ek", "aik", "one"), "1"),
    **dict.fromkeys(("do", "two"), "2"), **dict.fromkeys(("teen", "three"), "3"),
    **dict.fromkeys(("char", "chaar", "four"), "4"), **dict.fromkeys(("panch", "paanch", "five"), "5"),
    **dict.fromkeys(("chay", "chhe", "chhay", "che", "six"), "6"),
    **dict.fromkeys(("saat", "sat", "seven"), "7"), **dict.fromkeys(("aath", "ath", "eight"), "8"),
    **dict.fromkeys(("nau", "nine"), "9"),
}  # fmt: skip
PHONE_DIGITS = 7  # a run of digits this long or more is a phone number given
# Words that tell an age was said: units, and numbers as words (not "do" or "saath", common words too)
AGE_UNITS = {"saal", "sal", "baras", "year", "years", "yr", "yrs"}  # not months: "pichly mahiny" is a time
MONTHS = {"mahine", "mahiny", "maheene", "month", "months"}
APPROXIMATE = {"kam", "zyada", "ziada", "zada", "upar", "uper", "neeche", "less", "more", "over", "under"}
NUMBER_WORDS = {
    "ek", "aik", "teen", "char", "chaar", "panch", "paanch", "chay", "chhe", "chhay", "aath", "nau", "das",
    "dus", "gyarah", "gyara", "barah", "bara", "terah", "tera", "chodah", "chouda", "pandrah", "pandra",
    "solah", "sola", "satrah", "satra", "atharah", "athara", "unees", "unnees", "bees", "ikkees", "ikees",
    "bais", "baees", "teis", "tees", "chobees", "chaubees", "pachees", "pachis", "chabbees", "chabees",
    "sattais", "satais", "athais", "untees", "unatees", "ikattees", "battees", "taintees", "chautees",
    "paintees", "chattees", "saintees", "artees", "untalees", "chalees", "chaalees", "iktalees", "bayalees",
    "paintalees", "pachaas", "pachas", "sattar", "assi", "assee", "nabbe", "sau",
}  # fmt: skip
# English number words match only as spelt: near spellings clash ("theek" and "three" are 0.8 alike)
ENGLISH_NUMBERS = {
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety",
}  # fmt: skip
# Words of a question about a test (what for, how to prepare, fasting, when): without any, a test named is
# wanted done (2026-12-11: "mny total rbc ka" pressed test_info, 2 of 3, though named for a booking)
QUESTION = {
    "kya", "kia", "kyun", "kyon", "kiun", "q", "kis", "kaise", "kesy", "kaisy", "kaisa", "kitna", "kitne",
    "kitni", "kb", "kab", "kahan", "matlab", "fasting", "khali", "pait", "tayyari", "tayari", "preparation",
    "prepare", "batain", "bataen", "bataein", "batayen", "btain", "btao", "batao", "bta", "btay", "bataye",
    "what", "why", "how", "when", "info", "maloomat", "malumat", "faida", "fayda", "hota", "hoti", "explain",
}  # fmt: skip
# A clear yes to a read-back or a go-ahead (the confirm tools; 2026-12-11: asked again after a reply with no
# tool, the 4B model took questions for answers)
CONFIRMS = {
    "g", "ji", "jee", "gee", "han", "haan", "haa", "hn", "ok", "okay", "theek", "thik", "thk", "sahi",
    "bilkul", "zaroor", "zarur", "yes", "yeah", "done", "confirm", "conform", "correct", "perfect", "book",
    "krdo", "kardo", "kardein", "krdein", "karden", "krden", "karein", "krein", "kar", "kr", "chalo",
    "chalein", "aage", "agy", "agay", "aagay", "barho", "barhen", "barhein", "bhej", "bhejo", "bhejein",
    "bhejdo", "baijh", "baijhy", "baijho", "chalega",
}  # fmt: skip
# "kal ki jagah parson kar do" asks a change, not a yes
CHANGE = {
    "jagah", "jaga", "bajaye", "bajae", "instead", "change", "badal", "badla", "badlo", "badalna", "badlna",
    "tabdeel", "tabdeeli", "galat", "ghalat", "ghlt", "glt",
}  # fmt: skip
# A yes held back: unsure or with a "but" (2026-12-14: "theek hai shayad" and "theek hai lekin..." confirmed
# a booking)
HEDGES = {
    "shayad", "shaid", "shayd", "lekin", "laikin", "lkn", "magar", "mgr", "but", "maybe", "perhaps",
    "probably", "sochta", "sochti", "soch", "sochna", "sochke", "sochkar", "dekhta", "dekhti", "wait",
    "ruko", "rukain", "rukiye",
}  # fmt: skip
# How the caller pays, and a discount (a question about it is no answer: 2026-12-11, "card pr koi discount ho
# ga" set the payment to card on the 4B model)
CASH = {"cash", "kash", "naqd", "naqad", "nakad", "nakd", "naqdi"}
CARD = {"card", "kard", "debit", "credit", "atm", "visa", "master", "mastercard"}
# Ways to pay the visit does not take (only cash or card)
OTHER_PAYMENTS = {
    "easypaisa", "easypesa", "jazzcash", "jazcash", "jazz", "online", "bank", "transfer", "cheque",
    "wallet", "raast", "sadapay", "nayapay", "upaisa",
}  # fmt: skip
DISCOUNT = {"discount", "dicount", "discont", "riayat", "riyayat", "concession"}
# Cancelling a booking (2026-12-11: told "agr ismy kia tw 2 mrtba add ho jay ga app dsri booking me kro" at
# the open bookings' question, the 9B model started cancelling booking 163)
CANCEL = {
    "cancel", "cancle", "cansel", "cancal", "kansil", "kensil", "mansookh", "mansukh", "mansoakh", "khatam",
    "khtm", "khatm", "radd", "rad",
}  # fmt: skip
# Taking something away: the booking only when it is the booking named (2026-12-14: "booking me se test
# hatana hai" and "CBC hata do" cancelled the booking)
REMOVE = {
    "delete", "remove", "hatado", "hatao", "hata", "hatana", "hatani", "hatwa", "hatwana", "nikal",
    "nikalo", "nikaal", "nikaldo",
}  # fmt: skip
BOOKING_WORDS = {"booking", "bukking", "appointment", "order", "request"}
# Asking for a person (2026-12-10: told "g btay ab agy kya krna h", the 4B model transferred the call, 2 of 3)
PERSON = {
    "insaan", "insan", "banda", "bande", "bandy", "agent", "operator", "representative", "human", "person",
    "supervisor", "manager", "staff", "officer", "kisi", "numainda", "numaindy", "transfer", "connect",
    "customer", "support", "helpline",
}  # fmt: skip
# The bot's Urdu when it offered a person (the caller's "g han" then agrees to it)
OFFERED_PERSON = ("نمائند", "کسی سے بات", "منتقل", "ٹرانسفر", "انسان", "عملے کے کسی")
# What each answer is called, so a change asked for names it (2026-12-10: "g btay ab agy kya krna h" pressed
# change_detail('card'); 2026-12-11: "g han is hi pate pr" pressed change_detail('phone'))
DETAIL_WORDS: dict[str, set[str]] = {
    "phone": {"number", "numbr", "nmbr", "numbar", "mobile", "phone", "fone", "contact"},
    "patient": {"naam", "nam", "name", "mareez", "mariz", "marez", "marezz", "patient", "banda", "bandi"},
    "address": {"pata", "pta", "pate", "pty", "pte", "address", "adress", "adres", "ghar", "ghr", "location",
                "jagah", "makan", "ilaqa", "area", "block", "town", "street", "gali"},
    "tests": {"test", "tests", "tst"},
    "card": {"card", "kard", "discount"},
    "day": {"din", "day", "date", "tareekh", "tarikh", "tareek", "kal", "parson", "parso", "aaj", "aj",
            "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "peer", "pir",
            "mangal", "budh", "jumerat", "jumeraat", "jumma", "juma", "jumay", "jummah", "jumah", "hafta",
            "hafte", "itwar", "itwaar", "week", "agle", "agly", "parsoon", "tarik"},
    "time": {"waqt", "wqt", "time", "baje", "bje", "bjy", "bajy", "subah", "subha", "sham", "shaam",
             "dopahar", "dopehar", "raat", "rat", "am", "pm", "saarhe", "sarhe", "sare", "sawa", "paune",
             "pone", "dhai", "dedh", "derh"},
    "payment": {"payment", "cash", "card", "online", "paisay", "paise", "paisy", "adaigi", "easypaisa",
                "jazzcash", "bank"},
    "specialty": {"specialist", "specialty", "shoba", "department", "doctor", "dr", "daktar"},
    "branch": {"branch", "brnch", "lab", "jagah", "area", "town"},
    "doctor": {"doctor", "dr", "daktar", "doc"},
}  # fmt: skip
# Words every address of the lab's callers shares: the bot serves Lahore only, so they pick no address
# (2026-12-14: "Lahore" alone chose the saved address that spelt it out)
PLACE_WORDS = {"lahore", "lahor", "lhr", "pakistan", "punjab", "city", "shehar", "shahar"}
# Doing another request first, the open one kept ("pehle doctor wala khatam karo")
FIRST = {"pehle", "pehly", "phle", "phly", "pahle", "first", "pehla"}
# Where a caller's words ask for two things: "appointment aur ghar pe CBC bhi"
_PARTS = re.compile(r",|\b(?:aur|or|and|phir|sath|saath)\b", re.IGNORECASE)
# Urdu script (the Arabic block, U+0600 to U+06FF): words the checks cannot read, so they let it through
URDU_LETTERS = re.compile(r"[؀-ۿ]")


def words(lines: Iterable[str]) -> list[str]:
    """The words and numbers of the caller's lines, normalized."""
    return [word for line in lines for word in tokens(line)]


def _near(word: str, listed: set[str]) -> bool:
    return word in listed or (len(word) > 3 and any(closeness(word, other) >= NEAR for other in listed))


def says_any(said: Sequence[str], listed: set[str], *, near: bool = False) -> bool:
    """Whether a word said is listed; with `near`, also a word of four letters or more spelt nearly so
    (for long words the speech-to-text spells differently; short ones such as "nahi" and "nayi" would
    clash)."""
    return any(_near(word, listed) if near else word in listed for word in said)


def numbers(said: Sequence[str]) -> list[int]:
    """The numbers said in digits (any script's)."""
    return [int(word) for word in said if word.isdecimal()]


def digits_said(lines: Sequence[str]) -> str:
    """The longest run of digits the caller said, in digits or one by one in words ("0300 123 4567",
    "zero teen zero zero ek do teen ..."); a word after digits ("likh do") ends the run."""
    best = run = ""
    for word in words(lines):
        digit = word if word.isdecimal() else DIGIT_WORDS.get(word)
        if digit is None or (not word.isdecimal() and not run and word == "do"):
            run = ""
            continue
        run += digit
        best = max(best, run, key=len)
    return best


def meaningful(said: Sequence[str]) -> bool:
    """Whether the words hold more than sounds and fillers (speech-to-text writes noise as "hmm", "aa")."""
    return any(word not in FILLERS and (len(word) > 1 or word.isdecimal() or word == "g") for word in said)


def age_said(lines: Sequence[str]) -> int | None:
    """The age in years the caller's digits give with their unit: "28 saal" is 28, "6 mahine" is 0
    (2026-12-14: the model sent 0.5, then 1); None without a number and a unit."""
    said = words(lines)
    for index, word in enumerate(said):
        if not word.isdecimal():
            continue
        unit = set(said[index + 1 : index + 3])
        if APPROXIMATE & set(said[index + 1 : index + 5]):  # "1 saal se kam": no age said exactly
            return None
        if says_any(list(unit), MONTHS, near=True):
            return int(word) // 12
        if unit & AGE_UNITS:
            return int(word)
    return None


def age_missing(lines: Sequence[str], age: int) -> str | None:
    """Why `age` is not the age the caller said, or None when it may be (also when the words cannot tell:
    Urdu script, a number word not listed). Digits said must hold it."""
    said = words(lines)
    if any(URDU_LETTERS.search(line) for line in lines):
        return None
    said_numbers = numbers(said)
    if said_numbers:
        months = says_any(said, MONTHS, near=True)
        if age in said_numbers or (age == 0 and months):
            return None
        return f"the caller said {', '.join(map(str, said_numbers))}, not {age}"
    if says_any(said, AGE_UNITS | NUMBER_WORDS, near=True) or says_any(said, ENGLISH_NUMBERS):
        return None
    return "the caller has not said the patient's age"


def gender_missing(lines: Sequence[str], gender: str) -> str | None:
    """Why `gender` is not the gender the caller said, or None when it is (or the words cannot tell)."""
    said = words(lines)
    # A word on one list is not taken as a near spelling of a word on the other ("larki", "larka")
    unlisted = [word for word in said if word not in MALE | FEMALE]
    male = says_any(said, MALE) or says_any(unlisted, MALE, near=True)
    female = says_any(said, FEMALE) or says_any(unlisted, FEMALE, near=True)
    male = male or any(word in line for line in lines for word in URDU_MALE)
    female = female or any(word in line for line in lines for word in URDU_FEMALE)
    if male and female:
        return None  # e.g. "ammi ka beta": the model decides
    if male or female:
        said_gender = "male" if male else "female"
        return None if said_gender == gender else f"the caller said {said_gender}"
    if any(URDU_LETTERS.search(line) for line in lines):
        return None
    return "the caller has not said whether the patient is male or female"


def chose(lines: Sequence[str], option: str, options: Sequence[str]) -> bool:
    """Whether the caller's words pick `option` out of the `options` just read out: its own words (the
    words all options share do not count), its full name, its place ("the second one"), or with one
    option a yes. With several, a yes or "wohi" picks none (2026-12-14: "wohi purana address" took the
    first of two)."""
    said = words(lines)
    if not said:
        return False
    if any(tokens(option) == tokens(line) for line in lines):
        return True
    telling = " ".join(word for word in said if word not in PLACE_WORDS)
    scores = option_scores(telling, options, NEAR)
    best = max(scores, default=0.0)
    if best > 0:
        return scores[list(options).index(option)] == best and scores.count(best) == 1
    place = position(said, len(options))
    if place is not None:
        return place == list(options).index(option)
    return len(options) == 1 and says_any(said, YES | ORDINALS)


def position(said: Sequence[str], count: int) -> int | None:
    """The place among `count` options the words name ("dusri wali": 1, "aakhri": the last), the last named
    counting; BEYOND when they name one past the list ("teesri" of two); None when they name no place."""
    places = [POSITIONS[word] for word in _not_denied(list(said)) if word in POSITIONS]
    if not places or not count:
        return None
    place = places[-1]
    if place >= count:
        return BEYOND
    return place % count


def as_said(value: str, lines: Sequence[str]) -> str:
    """`value` in the caller's own spelling: a word of it they did not say is replaced by the word they
    said nearest to it, and left out when they said none like it (2026-12-14: told "ali rza", the model
    sent "Ali Raza", which skipped asking about the close name). Words in Urdu script, or none of the
    value said, leave it as it is."""
    if any(URDU_LETTERS.search(line) for line in lines):
        return value
    said = words(lines)
    kept = []
    for word in value.split():
        own = tokens(word)
        if not own or all(part in said for part in own):
            kept.append(word)
            continue
        nearest = max(said, key=lambda other: closeness(own[0], other), default="")
        if nearest and closeness(own[0], nearest) >= SPELLING:
            kept.append(nearest.capitalize() if word[:1].isupper() else nearest)
    return " ".join(kept) or value


def asks_new(lines: Sequence[str], offered: int) -> bool:
    """Whether the caller asks for a new or another booking ("nayi booking", "dsri booking me kro") when
    `offered` bookings were read out; not when a "no" follows it ("nayi booking nahi chahiye")."""
    listed = NEW | (ANOTHER if offered == 1 else set())
    return any(word in listed for word in _not_denied(words(lines)))


def names_word(lines: Sequence[str], word: str) -> bool:
    """Whether the caller said `word` (e.g. a booking's reference) without a "no" right after it ("163 me
    mat dalo")."""
    return word.casefold() in _not_denied(words(lines))


def _not_denied(said: list[str]) -> list[str]:
    """The words said, but those a "no" follows within three words."""
    return [word for index, word in enumerate(said) if not NOT & set(said[index + 1 : index + 4])]


def names_test(lines: Sequence[str], name: str) -> bool:
    """Whether the caller's words name the test `name`: a word of it said or spelt near it ("cbs" for
    CBC, "vitamen d"), not only "test" (2026-12-14: "khoon ka test" was sent as CBC). Urdu script cannot
    be read, so it lets the name through."""
    if any(URDU_LETTERS.search(line) for line in lines):
        return True
    said = [word for word in words(lines) if word not in TEST_WORDS]
    own = [word for word in tokens(name) if word not in TEST_WORDS]
    return any(
        closeness(word, other) >= TEST_NEAR or (len(word) > 3 and other.startswith(word))
        for word in own
        for other in said
    )


def mentions(lines: Sequence[str], text: str) -> bool:
    """Whether the caller's words hold a word of `text` of three letters or more, by closeness."""
    said = words(lines)
    return any(_near(word, set(said)) for word in tokens(text) if len(word) >= 3)


def requests_named(
    lines: Sequence[str], named_by: Mapping[str, Collection[str]], prefer: Collection[str] = ()
) -> list[str]:
    """The requests the caller's words ask for, in the order said, one for each part of them ("Dr Ahmed
    ka appointment aur ghar pe CBC bhi"): of those whose words a part holds, one in `prefer` (a request
    left half done), else the first in `named_by`'s order."""
    named: list[str] = []
    for line in lines:
        for part in _PARTS.split(line):
            said = words([part])
            matching = [key for key, listed in named_by.items() if says_any(said, set(listed), near=True)]
            if not matching:
                continue
            key = next((key for key in matching if key in prefer), matching[0])
            if key not in named:
                named.append(key)
    return named


def says_no(lines: Sequence[str]) -> bool:
    """Whether the caller's words hold a "no" (nahi, nh, na, no, none)."""
    return says_any(words(lines), NOT | {"none", "nope", "nahin"})


def asks_person(lines: Sequence[str], offered: bool) -> bool:
    """Whether the caller asks for a person, or agrees to one the bot `offered` just before."""
    said = words(lines)
    return says_any(said, PERSON, near=True) or (offered and says_any(said, YES))


def names_detail(lines: Sequence[str], detail: str, value_words: Iterable[str] = ()) -> bool:
    """Whether the caller's words name the answer `detail` (its own words, or words of its present value,
    e.g. the patient's name), so a change of it was asked for; True for an answer with no words listed."""
    listed = DETAIL_WORDS.get(detail)
    if listed is None:
        return True
    if detail == "phone" and len(digits_said(lines)) >= PHONE_DIGITS:  # "nahi galat bola, 0321..."
        return True
    said = words(lines)
    return says_any(said, listed, near=True) or says_any(
        said, {word for word in value_words if len(word) > 2}
    )


def asks_about(lines: Sequence[str]) -> bool:
    """Whether the caller's words ask something (a question mark, or a question word)."""
    return any("?" in line or "؟" in line for line in lines) or says_any(words(lines), QUESTION)


def asks_cancel(lines: Sequence[str]) -> bool:
    """Whether the caller's words ask to cancel (cancel, mansookh, khatam ...), or to take away a booking
    ("booking hata do"), not something in it ("booking me se test hatana hai", "CBC hata do")."""
    said = words(lines)
    if _says_cancel(said):
        return True
    return says_any(said, REMOVE) and takes_booking_away(said)


def _says_cancel(said: Sequence[str]) -> bool:
    """A cancel word, also spelt near one; a word of taking away is none ("hata" is near "khatam")."""
    return says_any([word for word in said if word not in REMOVE], CANCEL, near=True)


def takes_booking_away(said: Sequence[str]) -> bool:
    """Whether the words taking something away name the booking alone: no test and no "from" in it."""
    return (
        says_any(said, BOOKING_WORDS, near=True)
        and not says_any(said, DETAIL_WORDS["tests"])
        and "se" not in said
    )


def removes_from_booking(lines: Sequence[str]) -> bool:
    """Whether the caller's words take something out of a booking rather than the booking away."""
    said = words(lines)
    return says_any(said, REMOVE) and not _says_cancel(said) and not takes_booking_away(said)


def agrees(lines: Sequence[str]) -> bool:
    """Whether the caller's words clearly say yes: a yes, and no "no", no change, no doubt or "but" and no
    question."""
    said = words(lines)
    return (
        says_any(said, CONFIRMS)
        and not says_any(said, NOT)
        and not says_any(said, CHANGE, near=True)
        and not says_any(said, HEDGES)
        and not asks_about(lines)
        and not any("..." in line or "…" in line for line in lines)  # trailing off: "theek hai lekin..."
    )


def pays_by(lines: Sequence[str], method: str) -> bool:
    """Whether the caller's words say they pay so ("cash", "card"), and ask nothing about a discount."""
    said = words(lines)
    if says_any(said, DISCOUNT, near=True) or asks_about(lines):
        return False
    return says_any(said, CASH if method == "cash" else CARD, near=True)


def pays_other_way(lines: Sequence[str]) -> bool:
    """Whether the caller names a way to pay the visit does not take (easypaisa, a bank transfer), and
    neither cash nor card."""
    said = words(lines)
    return (
        says_any(said, OTHER_PAYMENTS, near=True)
        and not says_any(said, CASH, near=True)
        and not says_any(said, CARD)
    )


def picked(lines: Sequence[str], options: Sequence[str]) -> str | None:
    """The one option the caller's words pick by its own words (e.g. "dengue wala"); None when they pick
    none or several alike."""
    if not lines or not options:
        return None
    scores = option_scores(" ".join(lines), options, NEAR)
    best = max(scores)
    return options[scores.index(best)] if best > 0 and scores.count(best) == 1 else None


def says_when(lines: Sequence[str], detail: str) -> bool:
    """Whether the caller's words give a day or a time (`detail`: "day" or "time"): its words, or a number
    in digits or words ("saarhe gyarah")."""
    said = words(lines)
    return (
        bool(numbers(said))
        or says_any(said, NUMBER_WORDS, near=True)
        or says_any(said, ENGLISH_NUMBERS)
        or names_detail(lines, detail)
    )
