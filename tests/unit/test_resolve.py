from __future__ import annotations

import pytest

from cll_bot.core.models import Candidate, ResolveStatus
from cll_bot.core.resolve import ResolveConfig, classify

CONFIG = ResolveConfig()


def ranked(*scored: tuple[str, float]) -> list[Candidate]:
    return [Candidate(str(i), name, score) for i, (name, score) in enumerate(scored)]


@pytest.mark.parametrize(
    ("query", "candidates", "status", "names"),
    [
        ("xyz", [], ResolveStatus.NONE, []),
        ("xyz", ranked(("Lipid Profile", 0.3)), ResolveStatus.NONE, []),
        (
            "vitamin d",
            ranked(("Serum 25-OH Vitamin D", 0.95)),
            ResolveStatus.RESOLVED,
            ["Serum 25-OH Vitamin D"],
        ),
        (
            "vitamn",
            ranked(("Vitamin B12", 0.7), ("Lipid Profile", 0.55)),
            ResolveStatus.CONFIRM,
            ["Vitamin B12"],
        ),
        (
            "lipid",
            ranked(("Lipid Profile", 0.9), ("Lipid Profile Random", 0.9), ("Glucose", 0.5)),
            ResolveStatus.AMBIGUOUS,
            ["Lipid Profile", "Lipid Profile Random"],
        ),
        (
            "Lipid  profile ",
            ranked(("Lipid Profile Random", 1.0), ("Lipid Profile", 1.0)),
            ResolveStatus.RESOLVED,
            ["Lipid Profile"],
        ),
    ],
)
def test_classify(query, candidates, status, names):
    result = classify(query, candidates, CONFIG)

    assert (result.status, [c.name for c in result.candidates]) == (status, names)


def test_ambiguous_options_are_capped():
    candidates = ranked(*((f"Test {i}", 0.8) for i in range(6)))

    assert len(classify("test", candidates, ResolveConfig(max_options=2)).candidates) == 2


def test_thresholds_come_from_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RESOLVE_ACCEPT_SCORE", "0.75")
    monkeypatch.setenv("RESOLVE_MAX_OPTIONS", "4")

    config = ResolveConfig.from_env()

    assert (config.accept_score, config.max_options, config.min_score) == (0.75, 4, CONFIG.min_score)
