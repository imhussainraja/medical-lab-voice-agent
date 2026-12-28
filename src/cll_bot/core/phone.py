"""Phone number helpers for Pakistani numbers, as caller IDs and lab systems write them."""

from __future__ import annotations

COUNTRY_CODE = "92"
INTERNATIONAL_PREFIX = "00"
MOBILE_PREFIX = "03"
MOBILE_LENGTH = 11


def to_local_number(raw: str | None) -> str | None:
    """Return the number in local form ("03009999999"), or None when it has no digits.

    Accepts "+92 305 5348100", "923009999999", "00923009999999" and "0300-9999999".
    Anything that is not a +92 number (an extension such as "2000") is returned as its digits.
    """
    digits = "".join(c for c in raw or "" if "0" <= c <= "9")
    international = INTERNATIONAL_PREFIX + COUNTRY_CODE
    if digits.startswith(international):
        digits = "0" + digits[len(international) :]
    elif digits.startswith(COUNTRY_CODE) and len(digits) == 12:
        digits = "0" + digits[len(COUNTRY_CODE) :]
    return digits or None


def is_mobile(number: str | None) -> bool:
    """A Pakistani mobile number in local form ("03XXXXXXXXX")."""
    return bool(number) and len(number) == MOBILE_LENGTH and number.startswith(MOBILE_PREFIX)
