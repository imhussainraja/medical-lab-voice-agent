from __future__ import annotations

import pytest

from cll_bot.core.phone import to_local_number


@pytest.mark.parametrize(
    ("raw", "local"),
    [
        ("03001234567", "03001234567"),
        ("0300-1234567", "03001234567"),
        ("+92 300 1234567", "03001234567"),
        ("923001234567", "03001234567"),
        ("00923001234567", "03001234567"),
        ("2000", "2000"),  # softphone extension, not a +92 number
    ],
)
def test_converts_to_local_form(raw: str, local: str):
    assert to_local_number(raw) == local


@pytest.mark.parametrize("raw", [None, "", "anonymous"])
def test_no_digits_is_none(raw: str | None):
    assert to_local_number(raw) is None
