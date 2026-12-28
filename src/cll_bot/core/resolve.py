"""Turn ranked lookup candidates into a resolve decision (plan 7.5). Shared by every KnowledgeBase adapter."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from cll_bot.core.env import env_float, env_int
from cll_bot.core.models import Candidate, ResolveResult, ResolveStatus
from cll_bot.core.text import normalize


@dataclass(frozen=True)
class ResolveConfig:
    min_score: float = 0.5  # below this a candidate is not a match at all
    accept_score: float = 0.9  # a single clear candidate at or above this is taken without asking
    tie_margin: float = 0.1  # candidates this close to the best one make the result ambiguous
    max_options: int = 3  # options read out to the caller
    candidate_limit: int = 5  # candidates an adapter fetches per lookup
    word_match: float = 0.8  # spelling closeness at which two words count as the same (option picks)

    @classmethod
    def from_env(cls) -> ResolveConfig:
        return cls(
            min_score=env_float("RESOLVE_MIN_SCORE", cls.min_score),
            accept_score=env_float("RESOLVE_ACCEPT_SCORE", cls.accept_score),
            tie_margin=env_float("RESOLVE_TIE_MARGIN", cls.tie_margin),
            max_options=env_int("RESOLVE_MAX_OPTIONS", cls.max_options),
            candidate_limit=env_int("RESOLVE_CANDIDATE_LIMIT", cls.candidate_limit),
            word_match=env_float("RESOLVE_WORD_MATCH", cls.word_match),
        )


def classify(query: str, candidates: Iterable[Candidate], config: ResolveConfig) -> ResolveResult:
    """Decide from candidates scored against what the caller said.

    An exact name match wins outright, so a caller who repeats one of the offered options resolves it
    even when longer names contain it ("Lipid Profile" vs "Lipid Profile Random").
    """
    ranked = sorted(
        (c for c in candidates if c.score >= config.min_score), key=lambda c: c.score, reverse=True
    )
    if not ranked:
        return ResolveResult(ResolveStatus.NONE)
    exact = [c for c in ranked if normalize(c.name) == normalize(query)]
    if len(exact) == 1:
        return ResolveResult(ResolveStatus.RESOLVED, exact)
    best = ranked[0]
    close = [c for c in ranked if best.score - c.score <= config.tie_margin][: config.max_options]
    if len(close) > 1:
        return ResolveResult(ResolveStatus.AMBIGUOUS, close)
    status = ResolveStatus.RESOLVED if best.score >= config.accept_score else ResolveStatus.CONFIRM
    return ResolveResult(status, [best])
