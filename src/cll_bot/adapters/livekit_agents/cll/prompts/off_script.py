"""Wording for replies that answer nothing asked (cll/off_script.py): noise the STT made words of, or a
detail the caller will not give.

The 4B model pressed a step's tool on such words: "hmm" to the number question saved the caller's own
number (2026-12-02). With one tool for words that said nothing (not_understood), it took refusals
("me nh btana chahta", "number nahi batana") for noise, 0 of 3 each, and once made the patient "Me Nh
Btana Chahta" (2026-12-10): the tool now names two kinds to choose from. The code counts each kind (the
user, 2026-12-10): noise in a row asks again, then for a quieter place, then ends the call; a refusal is
explained and the caller asked whether to go on, a second one in the request drops it.
"""

from __future__ import annotations

from cll_bot.adapters.livekit_agents.cll.prompts import common

TOOL = "off_script"
UNCLEAR, REFUSES, CONFUSED, QUESTION, UPSET = "unclear", "refuses", "confused", "question", "upset"
ENDS_AFTER = 3  # answers in a row that said nothing, after which the call ends
ASKED = (
    "if nothing with a meaning came through (noise, a sound alone), they will not say it, they did not "
    f"understand you, they asked something no tool answers, or they are upset, call {TOOL}"
)
# A step's tool pressed after off_script took the caller's words in the same turn as no answer
NOT_AN_ANSWER = (
    f"The caller's words in this turn are no answer to the question ({TOOL} took them so): nothing is kept. "
    f"Say only what {TOOL}'s result says."
)
# A step's tool pressed though the caller said only sounds since its question (the code checks the words)
NOISE_PRESSED = (
    f"Nothing with a meaning came through since the question (only a sound such as 'hmm'), so nothing is "
    f"kept. Call {TOOL} with kind '{UNCLEAR}'."
)

SAY_AGAIN = "معذرت، آواز صاف نہیں آئی۔ ذرا دوبارہ بتا دیجیے۔"
QUIETER = "معذرت، آواز ابھی بھی صاف نہیں آ رہی۔ اگر ہو سکے تو کسی خاموش جگہ سے بات کر لیجیے۔"
# Asks the caller to phone again: nothing tells the team to call back
CALL_AGAIN = (
    "معذرت، آواز صاف نہ ہونے کی وجہ سے بات جاری رکھنا مشکل ہے۔ براہِ کرم تھوڑی دیر بعد دوبارہ کال کر "
    "لیجیے۔ اللہ حافظ۔"
)
NEEDED = "جی، کوئی بات نہیں۔ یہ تفصیل بکنگ کے لیے ضروری ہے، کیا ہم بکنگ جاری رکھیں؟"
NOTHING_KEPT = "Nothing is noted."


def unclear(in_a_row: int, again: str) -> str:
    """What to say after the caller's `in_a_row`-th answer in a row that said nothing (fewer than
    ENDS_AFTER); `again` asks the current question again."""
    if in_a_row == 1:
        return f"{NOTHING_KEPT} Say sorry that you could not hear them. {common.example(SAY_AGAIN)} {again}"
    return (
        f"{NOTHING_KEPT} The line is still unclear: say sorry and ask them kindly to speak from a quieter "
        f"place. {common.example(QUIETER)} {again}"
    )


ENDING = (
    "The line has been too unclear to go on: the call ends. Say sorry and ask them to call again later, "
    f"e.g. '{CALL_AGAIN}'"
)


def refused(current: str) -> str:
    """The caller's first refusal in a request: why it is needed, and whether to go on."""
    return (
        f"The caller does not want to give this. {NOTHING_KEPT} Say kindly that it is needed for the "
        f"booking and ask whether to go on. {common.example(NEEDED)} If they agree, ask the current "
        f"question again: {current} If they no longer want it, call stop_request."
    )


def confused(current: str) -> str:
    """The caller did not understand the bot: the current question again, more simply. Told only not to
    press off_script then, the 4B model still took "mjhy apki smjh nh ai" for noise (3 of 3, 2026-12-10)."""
    return (
        f"The caller did not understand you. {NOTHING_KEPT} Say sorry and ask the current question again "
        f"in fewer and simpler words than before: {current}"
    )


def question(current: str) -> str:
    """The caller asked something no tool answers (when the report comes, a discount): what the call's
    tools told already, else that the bot does not know (the user, 2026-12-10: "seedha inkar")."""
    again = f" Then ask the current question again: {current}" if current else ""
    return (
        f"{NOTHING_KEPT} If a tool's result earlier in this call tells the answer, answer briefly from it; "
        "otherwise say plainly that you do not have this information, never a guess, e.g. "
        f"'{common.NOT_KNOWN_URDU}'.{again}"
    )


# The caller is angry or rude (2026-12-14: "kya bakwas hai tum log" pressed record_patient with no name)
CALM = (
    "معذرت، اگر آپ کو کوئی پریشانی ہوئی ہے۔ ہم آپ کی پوری مدد کریں گے، یا آپ چاہیں تو ہمارے کسی نمائندے سے "
    "بات کروا دیں؟"
)


def upset(current: str) -> str:
    """The caller is angry or rude: stay calm and polite, offer help or a person, nothing noted."""
    then = f" If they want to go on, ask the current question again: {current}" if current else ""
    return (
        f"The caller is upset. {NOTHING_KEPT} Stay calm and polite, never argue: say sorry, and offer to "
        f"help or to put them through to a person (if they want one, call transfer_to_human). "
        f"{common.example(CALM)}{then}"
    )


REFUSED_AGAIN = (
    "The caller again does not want to give what is needed, so the request is dropped; nothing is saved. "
    f"Say kindly that it is no problem. {common.example(common.DROPPED)}"
)
NOTHING_ASKED = "Nothing is being asked now, so nothing is needed from the caller."
