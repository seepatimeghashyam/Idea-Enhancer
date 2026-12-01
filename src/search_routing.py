"""Low-cost preflight and conservative local-versus-online routing."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any


_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#.-]*")
_STOP_WORDS = frozenset(
    "a about an and are as at be by can for from how in into is it of on or that the their this to "
    "using with project idea system build make develop create based".split()
)
MIN_IDEA_WORDS = 5
MIN_CONTENT_TERMS = 4
MIN_LOCAL_SHARED_TERMS = 2
MIN_LOCAL_TERM_COVERAGE = 0.30


def _content_terms(text: str) -> list[str]:
    return list(
        dict.fromkeys(
            term.casefold()
            for term in _WORD.findall(text)
            if len(term) >= 3 and term.casefold() not in _STOP_WORDS
        )
    )


def assess_idea(idea: str) -> dict[str, Any]:
    """Return a transparent, deterministic specificity hint without model/API calls."""
    words = _WORD.findall(idea)
    content_terms = _content_terms(idea)
    needs_detail = len(words) < MIN_IDEA_WORDS or len(content_terms) < MIN_CONTENT_TERMS
    return {
        "word_count": len(words),
        "content_term_count": len(content_terms),
        "specificity": "needs_detail" if needs_detail else "sufficient",
        "suggestion": (
            "Add the problem, target users or environment, and one method or technology "
            "to improve discovery."
            if needs_detail
            else None
        ),
    }


def recommend_online_search(
    idea: str,
    matches: Sequence[Mapping[str, Any]],
    assessment: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Prefer online recall unless local results show lexical/vector consensus."""
    idea_assessment = assessment or assess_idea(idea)
    if idea_assessment.get("specificity") != "sufficient":
        return {
            "search_online": False,
            "reason": "idea_needs_detail",
            "local_confidence": "unknown",
        }

    terms = set(_content_terms(idea))
    for match in matches[:5]:
        shared = {
            term.casefold()
            for value in match.get("shared_elements", [])
            if isinstance(value, str)
            for term in _content_terms(value)
        }
        coverage = len(terms & shared) / len(terms) if terms else 0.0
        if (
            match.get("bm25_rank") == 1
            and match.get("vector_rank") == 1
            and len(terms & shared) >= MIN_LOCAL_SHARED_TERMS
            and coverage >= MIN_LOCAL_TERM_COVERAGE
        ):
            return {
                "search_online": False,
                "reason": "strong_local_match",
                "local_confidence": "strong",
            }

    return {
        "search_online": True,
        "reason": "no_local_match" if not matches else "local_match_uncertain",
        "local_confidence": "weak",
    }
