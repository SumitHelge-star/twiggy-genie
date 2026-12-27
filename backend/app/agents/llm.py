"""Configurable multi-provider LLM factory (Gemini, Groq, OpenRouter fallback)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class LLMCandidate:
    provider: str
    model: str
    llm: Any


def _build_gemini() -> LLMCandidate | None:
    if not settings.GEMINI_API_KEY:
        return None
    from langchain_google_genai import ChatGoogleGenerativeAI

    llm = ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.1,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=settings.LLM_MAX_RETRIES,
    )
    return LLMCandidate(provider="gemini", model=settings.GEMINI_MODEL, llm=llm)


def _build_groq() -> LLMCandidate | None:
    if not settings.GROQ_API_KEY:
        return None
    from langchain_groq import ChatGroq

    llm = ChatGroq(
        model=settings.GROQ_MODEL,
        groq_api_key=settings.GROQ_API_KEY,
        temperature=0.1,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=settings.LLM_MAX_RETRIES,
    )
    return LLMCandidate(provider="groq", model=settings.GROQ_MODEL, llm=llm)


def _build_openrouter() -> LLMCandidate | None:
    if not settings.OPENROUTER_API_KEY:
        return None
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=settings.OPENROUTER_MODEL,
        api_key=settings.OPENROUTER_API_KEY,
        base_url=settings.OPENROUTER_BASE_URL,
        temperature=0.1,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=settings.LLM_MAX_RETRIES,
    )
    return LLMCandidate(provider="openrouter", model=settings.OPENROUTER_MODEL, llm=llm)


def get_llm_candidates(preferred_provider: str | None = None) -> list[LLMCandidate]:
    """Return ordered list of initialized LLM candidates honoring provider preference."""
    order_map = {
        "gemini": [_build_gemini, _build_groq, _build_openrouter],
        "groq": [_build_groq, _build_gemini, _build_openrouter],
        "openrouter": [_build_openrouter, _build_gemini, _build_groq],
    }
    pref = (preferred_provider or settings.LLM_PROVIDER or "gemini").lower()
    builders = order_map.get(pref, order_map["gemini"])
    candidates: list[LLMCandidate] = []
    for fn in builders:
        try:
            cand = fn()
            if cand is not None:
                candidates.append(cand)
        except Exception as exc:
            logger.warning("Failed to initialize LLM candidate %s: %s", fn.__name__, exc)
    return candidates


def get_configured_llm(preferred_provider: str | None = None) -> tuple[Any | None, str]:
    cands = get_llm_candidates(preferred_provider)
    if not cands:
        return None, "none"
    return cands[0].llm, f"{cands[0].provider}:{cands[0].model}"
