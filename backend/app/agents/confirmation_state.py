"""Deterministic high-value & standard order confirmation state machine.

Decouples confirmation state transitions from LLM tool-call behavior so that:
- Preview generation alone NEVER counts as approval.
- First explicit approval on orders > ₹2,000 ALWAYS advances
  AWAITING_FIRST_CONFIRM -> AWAITING_SECOND_CONFIRM even if the LLM does NOT
  attempt `place_order`, while blocking `place_order` on that turn.
- Second explicit approval allows `place_order(high_value_confirmed=true)`.
- Unrelated messages, questions, and negated phrases NEVER advance state or
  permit `place_order`.
- Explicit cancellations clear pending confirmation state immediately.
- Expired, consumed, invalidated, or cart-modified confirmations reset to IDLE.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.commerce import Cart, OrderConfirmation

STATE_IDLE = "IDLE"
STATE_AWAITING_FIRST = "AWAITING_FIRST_CONFIRM"
STATE_AWAITING_SECOND = "AWAITING_SECOND_CONFIRM"

_CANCEL_RE = re.compile(
    r"^\s*no\s*[.!]?\s*$|"
    r"\b("
    r"cancel|abort|never\s*mind|stop|reject|skip|don'?t\s+(order|place|proceed|confirm)|"
    r"do\s+not\s+(order|place|proceed|confirm)|nahi\s+chahiye|mat\s+kar(o|\s+do)?|rehne\s+do|"
    r"cancel\s+kar(o|\s+do)?|no\s+thanks|no\s+way|nope"
    r")\b",
    re.IGNORECASE,
)

_NEGATION_OR_EDIT_RE = re.compile(
    r"\b("
    r"no|not|nope|don'?t|do\s+not|never|wait|hold\s+on|stop|cancel|abort|"
    r"change|modify|edit|update|replace|remove|delete|add|instead|without|"
    r"nahi|mat|rehne|ruko|badlo|hatao|hatado|aur|less|more|cheaper|faster|"
    r"maybe|later|later\b|unsure|think|probably|might"
    r")\b",
    re.IGNORECASE,
)

_CONFIRM_RE = re.compile(
    r"\b("
    r"yes|yep|yeah|yup|confirm(ed)?|double\s+confirm(ed)?|re-?confirm(ed)?|"
    r"approve(d)?|proceed|go\s+ahead|place\s+(the\s+|my\s+)?order|place\s+it|"
    r"order\s+now|haan|haa|hanji|ji\s+haan|pakka|confirm\s+kar(o|\s+do)?|order\s+kar(o|\s+do)?"
    r")\b",
    re.IGNORECASE,
)


def classify_confirmation_turn(message: str | None) -> str:
    """Return one of: 'cancel' | 'confirm' | 'other'."""
    text = (message or "").strip()
    if not text:
        return "other"

    # Questions are never implicit approval
    if "?" in text:
        return "other"

    # Explicit cancellation takes precedence
    if _CANCEL_RE.search(text):
        return "cancel"

    # Reject mixed/negated/editing statements even if they include 'yes'/'confirm'
    if _NEGATION_OR_EDIT_RE.search(text):
        return "other"

    if _CONFIRM_RE.search(text):
        return "confirm"

    return "other"


def _as_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def reconcile_pending_confirmation(
    db: Session, user_id: str, context: dict[str, Any]
) -> tuple[dict[str, Any], str | None]:
    """Cross-check conversation context against authoritative DB confirmation & cart rows.

    Returns (clean_context, invalidation_reason_or_None).
    """
    ctx = dict(context or {})
    pending = ctx.get("pending_confirmation")
    if not isinstance(pending, dict) or not pending.get("confirmation_id"):
        ctx.pop("pending_confirmation", None)
        ctx["confirmation_state"] = STATE_IDLE
        ctx["hv_first_confirm_seen"] = False
        return ctx, None

    cid = str(pending["confirmation_id"])
    conf = db.get(OrderConfirmation, cid)
    if not conf or conf.user_id != user_id:
        ctx.pop("pending_confirmation", None)
        ctx["confirmation_state"] = STATE_IDLE
        ctx["hv_first_confirm_seen"] = False
        return ctx, "INVALID_CONFIRMATION_ID"

    if conf.is_consumed:
        ctx.pop("pending_confirmation", None)
        ctx["confirmation_state"] = STATE_IDLE
        ctx["hv_first_confirm_seen"] = False
        return ctx, "CONFIRMATION_ALREADY_USED"

    if conf.is_invalidated:
        ctx.pop("pending_confirmation", None)
        ctx["confirmation_state"] = STATE_IDLE
        ctx["hv_first_confirm_seen"] = False
        return ctx, "CONFIRMATION_INVALIDATED"

    exp = _as_aware(conf.expires_at)
    if exp and datetime.now(timezone.utc) > exp:
        ctx.pop("pending_confirmation", None)
        ctx["confirmation_state"] = STATE_IDLE
        ctx["hv_first_confirm_seen"] = False
        return ctx, "CONFIRMATION_EXPIRED"

    cart = db.query(Cart).filter(Cart.user_id == user_id).first()
    if not cart or cart.id != conf.cart_id or cart.version != conf.cart_version:
        ctx.pop("pending_confirmation", None)
        ctx["confirmation_state"] = STATE_IDLE
        ctx["hv_first_confirm_seen"] = False
        return ctx, "CART_MODIFIED_AFTER_PREVIEW"

    # Normalize authoritative state fields
    if ctx.get("confirmation_state") not in (STATE_AWAITING_FIRST, STATE_AWAITING_SECOND):
        ctx["confirmation_state"] = (
            STATE_AWAITING_SECOND if ctx.get("hv_first_confirm_seen") else STATE_AWAITING_FIRST
        )
    ctx["hv_first_confirm_seen"] = ctx["confirmation_state"] == STATE_AWAITING_SECOND
    return ctx, None


def compute_turn_confirmation_policy(
    context: dict[str, Any], message: str
) -> dict[str, Any]:
    """Compute deterministic permission & next state BEFORE invoking the LLM."""
    pending = context.get("pending_confirmation")
    intent = classify_confirmation_turn(message)

    if not isinstance(pending, dict) or not pending.get("confirmation_id"):
        return {
            "state": STATE_IDLE,
            "intent": intent,
            "allow_place_order": False,
            "require_high_value_flag": False,
            "next_state_on_no_order": STATE_IDLE,
            "block_code": "NO_PENDING_CONFIRMATION",
            "cancel_pending": False,
        }

    requires_hv = bool(pending.get("requires_high_value_confirm"))
    cur_state = context.get("confirmation_state") or (
        STATE_AWAITING_SECOND if context.get("hv_first_confirm_seen") else STATE_AWAITING_FIRST
    )

    if intent == "cancel":
        return {
            "state": cur_state,
            "intent": "cancel",
            "allow_place_order": False,
            "require_high_value_flag": requires_hv,
            "next_state_on_no_order": STATE_IDLE,
            "block_code": "CONFIRMATION_CANCELLED_BY_USER",
            "cancel_pending": True,
        }

    if intent != "confirm":
        # Unrelated question/message: never advance state, never allow place_order
        return {
            "state": cur_state,
            "intent": "other",
            "allow_place_order": False,
            "require_high_value_flag": requires_hv,
            "next_state_on_no_order": cur_state,
            "block_code": "EXPLICIT_USER_CONFIRMATION_REQUIRED",
            "cancel_pending": False,
        }

    # Explicit confirmation received
    if cur_state == STATE_AWAITING_FIRST and requires_hv:
        # Advance deterministically to AWAITING_SECOND regardless of LLM tool calls,
        # while STRICTLY blocking place_order during this turn!
        return {
            "state": cur_state,
            "intent": "confirm",
            "allow_place_order": False,
            "require_high_value_flag": True,
            "next_state_on_no_order": STATE_AWAITING_SECOND,
            "block_code": "HIGH_VALUE_SECOND_CONFIRMATION_NEEDED",
            "cancel_pending": False,
        }

    # Either non-high-value first confirmation OR high-value second confirmation
    return {
        "state": cur_state,
        "intent": "confirm",
        "allow_place_order": True,
        "require_high_value_flag": requires_hv,
        "next_state_on_no_order": cur_state,
        "block_code": None,
        "cancel_pending": False,
    }
