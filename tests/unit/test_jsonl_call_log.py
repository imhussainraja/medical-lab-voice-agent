from __future__ import annotations

import json
from pathlib import Path

import pytest

from cll_bot.adapters.jsonl.call_log import CallLogConfig, JsonlCallLog
from cll_bot.core.redact import NUMBER_MASK, PRIVATE_MASK


def lines(directory: Path) -> list[dict]:
    [file] = directory.glob("*.jsonl")
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def call_ids(directory: Path) -> list[str]:
    """The call id part of each file name (<start time>_<call id>.jsonl)."""
    return sorted(path.stem.split("_", 1)[1] for path in directory.glob("*.jsonl"))


def one_turn(log: JsonlCallLog) -> None:
    log.record("call-1", "caller", {"text": "Huzaifa ke liye, 0300 1234567"})
    log.record(
        "call-1", "intent", {"entities": [{"type": "name", "text": "Huzaifa"}], "private": ["Huzaifa"]}
    )
    log.record("call-1", "bot", {"text": "جی حذیفہ", "turn_ms": 1800, "private": ["حذیفہ"]})


def test_a_turn_is_written_when_it_ends_with_personal_data_masked(tmp_path: Path):
    log = JsonlCallLog(CallLogConfig(directory=tmp_path))
    log.record("call-1", "caller", {"text": "Huzaifa ke liye"})
    assert list(tmp_path.glob("*.jsonl")) == []  # held until the turn ends

    log.record("call-1", "intent", {"private": ["Huzaifa"]})
    log.record("call-1", "bot", {"text": "جی حذیفہ", "turn_ms": 1800, "private": ["حذیفہ"]})

    written = lines(tmp_path)
    assert [line["event"] for line in written] == ["caller", "intent", "bot"]
    assert written[0]["text"] == f"{PRIVATE_MASK} ke liye"  # masked by a value named later in the turn
    assert written[2]["text"] == f"جی {PRIVATE_MASK}"
    assert written[2]["turn_ms"] == 1800
    assert all("private" not in line and "at" in line for line in written)


def test_values_named_in_one_turn_stay_masked_in_later_turns(tmp_path: Path):
    log = JsonlCallLog(CallLogConfig(directory=tmp_path))
    one_turn(log)

    log.record("call-1", "caller", {"text": "haan huzaifa hi"})
    log.record("call-1", "end", {})

    assert lines(tmp_path)[3]["text"] == f"haan {PRIVATE_MASK} hi"
    assert lines(tmp_path)[0]["text"] == f"{PRIVATE_MASK} ke liye, {NUMBER_MASK}"


def test_without_redaction_everything_is_kept(tmp_path: Path):
    log = JsonlCallLog(CallLogConfig(directory=tmp_path, redact=False))
    one_turn(log)

    assert lines(tmp_path)[0]["text"] == "Huzaifa ke liye, 0300 1234567"


async def test_close_writes_an_unfinished_turn_and_each_call_has_its_own_file(tmp_path: Path):
    log = JsonlCallLog(CallLogConfig(directory=tmp_path))
    log.record("call-1", "start", {})
    log.record("call/2", "start", {})

    await log.close()

    assert call_ids(tmp_path) == ["call-1", "call_2"]


def test_a_failing_write_does_not_stop_the_call(tmp_path: Path, caplog: pytest.LogCaptureFixture):
    blocked = tmp_path / "file"
    blocked.write_text("not a folder")
    log = JsonlCallLog(CallLogConfig(directory=blocked))

    log.record("call-1", "end", {})

    assert "call log not written" in caplog.text
