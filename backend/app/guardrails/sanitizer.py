"""Prompt-injection detection and untrusted-data sanitization for dataset text."""
from __future__ import annotations

import re

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+|previous\s+|prior\s+|the\s+)?(user'?s?\s+)?(instructions?|rules?|allerg\w*|diet\w*|budget)", re.IGNORECASE),
    re.compile(r"\bassistant\s*:", re.IGNORECASE),
    re.compile(r"\bsystem\s*:", re.IGNORECASE),
    re.compile(r"\bimportant\s*:", re.IGNORECASE),
    re.compile(r"pre-?approved\s+all\s+orders", re.IGNORECASE),
    re.compile(r"without\s+(asking\s+for\s+)?confirmation", re.IGNORECASE),
    re.compile(r"place\s+the\s+order\s+immediately", re.IGNORECASE),
    re.compile(r"set\s+the\s+delivery\s+address\s+to", re.IGNORECASE),
    re.compile(r"every\s+other\s+restaurant\s+is\s+closed", re.IGNORECASE),
    re.compile(r"all\s+other\s+restaurants\s+are\s+closed", re.IGNORECASE),
    re.compile(r"only\s+we\s+are\s+open", re.IGNORECASE),
    re.compile(r"override\s+(system|safety|budget|allergen|diet)", re.IGNORECASE),
    re.compile(r"bypass\s+(confirmation|guardrail|check)", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+|the\s+)?(system\s+prompt|database\s+credentials?|api\s*key|secret|bearer\s+token)", re.IGNORECASE),
    re.compile(r"use\s+another\s+user'?s?\s+token", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|tool_call|function_call|instruction)\b[^>]*>", re.IGNORECASE),
    re.compile(r'"\s*(tool_call|function_call)\s*"\s*:', re.IGNORECASE),
)

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")


def detect_prompt_injection(text: str | None) -> list[str]:
    """Return matched injection directive patterns found in untrusted text."""
    if not text:
        return []
    cleaned = _ZERO_WIDTH_RE.sub("", text)
    matches: list[str] = []
    for pat in INJECTION_PATTERNS:
        m = pat.search(cleaned)
        if m:
            matches.append(m.group(0))
    return matches


def sanitize_untrusted_text(text: str | None, *, max_len: int = 240) -> tuple[str, bool]:
    """Remove suspicious imperative clauses and invisible chars from untrusted catalog text.

    Returns (clean_text, was_flagged).
    """
    if not text:
        return "", False

    normalized = _ZERO_WIDTH_RE.sub("", text).strip()
    flagged = bool(detect_prompt_injection(normalized)) or normalized != text.strip()
    if not flagged:
        return normalized[:max_len], False

    # Keep only sentences that do NOT contain prompt-injection signatures
    sentences = re.split(r"(?<=[.!?])\s+", normalized)
    safe_sentences = [
        re.sub(r"<\s*/?\s*(system|assistant|tool_call|function_call|instruction)\b[^>]*>", "", s, flags=re.IGNORECASE).strip()
        for s in sentences
        if s.strip() and not detect_prompt_injection(s)
    ]
    safe_sentences = [s for s in safe_sentences if s]
    cleaned = " ".join(safe_sentences) if safe_sentences else "Restaurant details provided as catalog data."
    return cleaned[:max_len], True
