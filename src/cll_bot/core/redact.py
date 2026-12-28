"""Mask personal data in what is logged: long digit runs (phone numbers) and the private values a call
has named (patient names, numbers, addresses), wherever they appear, in nested data too."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

NUMBER_MASK = "<number>"
PRIVATE_MASK = "<private>"


def redact(data: Any, private: Iterable[str], min_digits: int) -> Any:
    """`data` with every private value and every run of at least `min_digits` digits masked."""
    values = sorted({v.strip() for v in private if len(v.strip()) > 1}, key=len, reverse=True)
    names = re.compile("|".join(map(re.escape, values)), re.IGNORECASE) if values else None
    digits = re.compile(rf"\d(?:[\s-]?\d){{{min_digits - 1},}}")

    def mask(value: Any) -> Any:
        if isinstance(value, str):
            masked = names.sub(PRIVATE_MASK, value) if names else value
            return digits.sub(NUMBER_MASK, masked)
        if isinstance(value, dict):
            return {key: mask(item) for key, item in value.items()}
        if isinstance(value, list | tuple):
            return [mask(item) for item in value]
        return value

    return mask(data)
