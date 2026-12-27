"""Structured logging helper (never logs tokens, passwords, or API keys)."""
from __future__ import annotations

import logging
import sys

REDACTED_KEYS = frozenset({"password", "password_hash", "token", "authorization", "api_key", "secret"})


def configure_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
        force=True,
    )


def sanitize_for_log(data: object) -> object:
    if isinstance(data, dict):
        return {
            k: ("***REDACTED***" if k.lower() in REDACTED_KEYS else sanitize_for_log(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [sanitize_for_log(x) for x in data]
    if isinstance(data, str) and data.lower().startswith("bearer "):
        return "Bearer ***REDACTED***"
    return data
