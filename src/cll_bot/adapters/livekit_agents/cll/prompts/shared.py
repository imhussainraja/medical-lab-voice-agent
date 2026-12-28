"""Wording for the steps every job shares: the mobile number, then the patient on that number."""

from __future__ import annotations

import re

from cll_bot.adapters.livekit_agents.cll.prompts.common import example
from cll_bot.core.phone import is_mobile, to_local_number

# Each refusal with its Urdu (2026-12-14: told only in English, the 4B model read "150 is not an age"
# out in English)
NOT_MOBILE = "That is not a whole mobile number (11 digits starting with 03); ask for it again. " + example(
    "معذرت، یہ نمبر مکمل نہیں ہے۔ براہِ کرم 03 سے شروع ہونے والا پورا موبائل نمبر بتا دیجیے۔"
)
# Asked with no person's name (2026-12-03: "mere liye" was sent as the phone number, and the bot told the
# caller "a mobile number is not a patient's name")
ASK_NAME = "جی ضرور۔ براہِ کرم پورا نام بتا دیجیے۔"
NO_NAME = (
    f"No person's name was given. Ask for the patient's full name, without saying why. {example(ASK_NAME)}"
)
# The caller said the patient was registered before (2026-12-11: the 4B model registered them as 0 years)
NOT_FOUND = (
    "معذرت، اس نمبر پر یہ نام نہیں ملا۔ براہِ کرم نام ویسے بتا دیجیے جیسے رجسٹر کروایا تھا، یا اگر نئے "
    "مریض ہیں تو ان کی عمر اور یہ کہ مرد ہیں یا خاتون۔"
)
ASK_AGE = "جی بہتر۔ مریض کی عمر کتنی ہے؟"
ASK_GENDER = "جی بہتر۔ مریض مرد ہیں یا خاتون؟"
NO_AGE = "That is not an age in years (0 to 120); ask for the patient's age again. " + example(
    "معذرت، یہ عمر درست نہیں لگ رہی۔ براہِ کرم مریض کی عمر سالوں میں بتا دیجیے۔"
)
NO_GENDER = f"Ask whether the patient is male or female. {example(ASK_GENDER)}"


def not_registered(age: str | None, gender: str | None) -> str:
    """record_new_patient refused: the age or the gender is not in the caller's words (each says why)."""
    if age and gender:
        what, urdu = "the age or gender", NOT_FOUND
    elif age:
        what, urdu = "the age", ASK_AGE
    else:
        what, urdu = "whether male or female", ASK_GENDER
    why = "; ".join(filter(None, [age, gender]))
    return (
        f"Nothing is registered: {why}. Never guess {what}; ask the caller for it. If they say the patient "
        f"was registered before, tell them kindly the name is not on this number. {example(urdu)}"
    )


# The patient step (the user, 2026-12-03): the name is asked, never the registered names read out; only
# names matching the name said are asked about (is_it_for, which_of). No match: a new patient's age and
# gender, or the name again, before anyone is registered.
NOT_ON_NUMBER = (
    "جی، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ اگر یہ نئے مریض ہیں تو ان کی عمر بتا دیجیے اور یہ کہ مرد ہیں یا "
    "خاتون، ورنہ نام دوبارہ بتا دیجیے۔"
)
# A change or a cancel asks whose booking it is (the user, 2026-12-03); a name not on the number is asked
# again, as no new patient is registered there.
BOOKED_FOR = "بکنگ"
ASK_BOOKED_PATIENT = "جی، یہ بکنگ کس مریض کے لیے کروائی تھی؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔"
NAME_NOT_FOUND = "معذرت، یہ نام اس نمبر پر رجسٹرڈ نہیں ہے۔ براہِ کرم مریض کا نام دوبارہ بتا دیجیے۔"


# A change told back (the user, 2026-12-03): what is changed, in Urdu, by the answer changed
CHANGED_NOUNS = {
    "phone": "نمبر",
    "patient": "مریض",
    "specialty": "شعبہ",
    "branch": "برانچ",
    "doctor": "ڈاکٹر",
    "payment": "ادائیگی کا طریقہ",
}


def go_on_with(request: str) -> str:
    """A request left half done or asked for earlier, offered back (the switching rule)."""
    return f"آپ کی {request} والی بات ابھی باقی ہے۔ کیا اب اسے آگے بڑھائیں؟"


def changed(noun: str, value: str) -> str:
    """An answer changed, e.g. the day: "the day changed to Saturday 5 December"."""
    return f"جی، {noun} بدل کر {value} کر دیا گیا ہے۔"


def new_address(text: str) -> str:
    """A new address noted, after the caller changed it."""
    return f"جی، آپ کا نیا پتہ {text} نوٹ کر لیا گیا ہے۔"


def ask_patient(booking: str) -> str:
    """The patient's name, for what the job books (in Urdu: ٹیسٹ, اپوائنٹمنٹ)."""
    return f"جی بہتر۔ یہ {booking} کس کے لیے ہے؟ براہِ کرم مریض کا پورا نام بتا دیجیے۔"


def is_it_for(booking: str, name: str) -> str:
    """Whether the booking is for the one registered name matching the name said, not in full (the user,
    2026-12-03: "apke number par Usama Kareem hain, kya yeh isi ke liye hai?")."""
    return f"جی، آپ کے نمبر پر {name} رجسٹرڈ ہیں۔ کیا یہ {booking} انہی کے لیے ہے؟"


def which_of(names: list[str], booking: str) -> str:
    """Which of the registered names matching the name said the booking is for; only these are read out."""
    listed = "، ".join(names[:-1]) + f" اور {names[-1]}"
    return f"جی، آپ کے نمبر پر یہ ملتے جلتے نام ہیں: {listed}۔ یہ {booking} کس کے لیے ہے؟"


def keep_or_change(phone: str, patient: str | None = None, address: str | None = None) -> str:
    """Whether to keep the number, patient and address given earlier in the call (the design, 2026-12-01)."""
    parts = [f"نمبر {phone}"]
    parts += [f"مریض {patient}"] if patient else []
    parts += [f"پتہ {address}"] if address else []
    listed = parts[0] if len(parts) == 1 else "، ".join(parts[:-1]) + f" اور {parts[-1]}"
    return f"جی، پہلے والی تفصیل، {listed}، ہی رکھوں یا کچھ بدلنا ہے؟"


def ask_phone(own: str | None) -> str:
    """The phone question; it offers the number the caller is calling from, when there is one."""
    if own:
        return f"شکریہ۔ اس بکنگ کے لیے کیا آپ کا یہی نمبر {own} لکھ دوں، یا کوئی اور نمبر دینا چاہیں گے؟"
    return "شکریہ۔ اس بکنگ کے لیے اپنا موبائل نمبر بتا دیجیے۔"


def ask_booked_phone(own: str | None) -> str:
    """For a change or a cancel: the number the booking was made on (it finds the booking); it offers the
    number the caller is calling from, when there is one."""
    if own:
        return f"جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ کیا اسی نمبر {own} پر؟"
    return "جی ضرور۔ یہ بکنگ کس موبائل نمبر پر کروائی تھی؟ وہ نمبر بتا دیجیے۔"


# Words that are no person's name: the model sent record_patient('Caller') for "mera apna test hai"
# (2026-12-03), 'marezz' for "me marezz or test ka name nh btana chahta ho" and "Me Nh Btana Chahta" for a
# refusal (2026-12-10)
NOT_NAMES = {
    "mareez", "marez", "marezz", "mariz", "patient", "name", "naam", "nam", "test", "mera", "meri", "mere",
    "apna", "apni", "khud", "caller", "user", "me", "main", "mai", "hum", "ham", "unknown", "none", "self",
    "liye", "lye", "ka", "ki", "ke", "ko", "wala", "wali", "for", "my", "is", "ye", "yeh",
    # 2026-12-11: "acha ismy 1 or test add kro" became the patient "Ismy 1" (4B, 2 of 3)
    "ismy", "isme", "ismein", "usmy", "usme", "usmein", "or", "aur", "add", "kro", "karo", "krdo", "kardo",
    "h", "hai", "acha", "achha", "theek", "thk", "g", "ji", "han", "haan", "booking", "number", "ghar", "ghr",
    "pr", "par", "mujhe", "mjhy", "mujhy", "mny", "maine", "krna", "karna", "krwana", "karwana", "chahiye",
}  # fmt: skip
SAYS_NO = {"nahi", "nhi", "nh", "na", "mat", "nahin"}


def is_name(text: str) -> bool:
    """Whether the text can be a person's name: it has a letter and is not a template such as "[Patient's
    full name]" (seen on the Space)."""
    return any(char.isalpha() for char in text) and not any(char in "[]{}<>" for char in text)


def no_name_words(text: str) -> bool:
    """Whether the text is made only of words that are no name, or has a "no" in it (checked when it
    matches no name registered on the number)."""
    words = set(re.findall(r"[^\W\d_]+", text.casefold()))
    return words <= NOT_NAMES or bool(words & SAYS_NO) or any(char.isdigit() for char in text)


def own_number(caller_number: str | None) -> str | None:
    """The number the caller is calling from, when it is a mobile one the booking can use."""
    number = to_local_number(caller_number)
    return number if is_mobile(number) else None
