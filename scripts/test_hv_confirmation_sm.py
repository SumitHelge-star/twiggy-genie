"""Comprehensive verification of the deterministic >₹2,000 confirmation state machine,
verified-receipt synthesis fallback, actionable zero-tool recovery, delayed previews,
and 3 repeated independent live LLM >₹2,000 confirmation workflows.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import uvicorn
from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["ORDER_STAGE_ADVANCE_SECONDS"] = "0"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"
PORT = 8793
BASE_URL = f"http://127.0.0.1:{PORT}"
os.environ["MCP_SERVER_URL"] = f"{BASE_URL}/mcp"

from app.agents.confirmation_state import (  # noqa: E402
    STATE_AWAITING_FIRST,
    STATE_AWAITING_SECOND,
    STATE_IDLE,
    classify_confirmation_turn,
    compute_turn_confirmation_policy,
    reconcile_pending_confirmation,
)
from app.agents.graph import (  # noqa: E402
    _SideEffectOccurredError,
    _is_actionable_request,
    run_agent_turn,
)
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.commerce import Cart, Order, OrderConfirmation  # noqa: E402
from app.models.user import User  # noqa: E402


async def run_deterministic_checks() -> dict[str, bool]:
    init_db()
    checks: dict[str, bool] = {}

    def ok(name: str, cond: bool) -> None:
        checks[name] = bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] SM :: {name}")

    # 1-3. Intent classification
    confirms = ["yes", "yes confirm", "confirm order", "yes double confirm", "go ahead", "haan confirm", "pakka", "order karo"]
    ok("explicit_confirms_recognized", all(classify_confirmation_turn(m) == "confirm" for m in confirms))

    cancels = ["cancel", "no", "nope", "don't order", "never mind", "nahi chahiye", "mat karo", "cancel kar do"]
    ok("explicit_cancels_recognized", all(classify_confirmation_turn(m) == "cancel" for m in cancels))

    others = [
        "is it peanut free?",
        "show my cart",
        "yes, can you make it less spicy?",
        "wait hold on",
        "yes but remove peanuts",
        "maybe later",
        "what is the delivery ETA?",
        "thanks",
        "something else",
    ]
    ok("unrelated_and_questions_never_approve", all(classify_confirmation_turn(m) == "other" for m in others))

    # 4-8. State transitions
    ctx_std = {"pending_confirmation": {"confirmation_id": "CONF-1", "total": 500, "requires_high_value_confirm": False}, "confirmation_state": STATE_AWAITING_FIRST}
    p_std = compute_turn_confirmation_policy(ctx_std, "yes confirm")
    ok("standard_order_first_confirm_allowed", p_std["allow_place_order"] is True and p_std["require_high_value_flag"] is False)

    ctx_hv = {"pending_confirmation": {"confirmation_id": "CONF-HV", "total": 2913, "requires_high_value_confirm": True}, "confirmation_state": STATE_AWAITING_FIRST}
    p_hv1 = compute_turn_confirmation_policy(ctx_hv, "yes confirm")
    ok(
        "hv_first_confirm_blocks_place_and_advances_state",
        p_hv1["allow_place_order"] is False
        and p_hv1["next_state_on_no_order"] == STATE_AWAITING_SECOND
        and p_hv1["block_code"] == "HIGH_VALUE_SECOND_CONFIRMATION_NEEDED",
    )

    ctx_hv2 = {**ctx_hv, "confirmation_state": STATE_AWAITING_SECOND, "hv_first_confirm_seen": True}
    p_hv2 = compute_turn_confirmation_policy(ctx_hv2, "yes double confirm")
    ok("hv_second_confirm_allows_place", p_hv2["allow_place_order"] is True and p_hv2["require_high_value_flag"] is True)

    p_unrel = compute_turn_confirmation_policy(ctx_hv2, "what is the ETA?")
    ok("unrelated_during_second_confirm_blocked_and_preserves_state", p_unrel["allow_place_order"] is False and p_unrel["next_state_on_no_order"] == STATE_AWAITING_SECOND)

    p_can = compute_turn_confirmation_policy(ctx_hv2, "cancel order")
    ok("cancel_during_confirmation_resets_idle", p_can["allow_place_order"] is False and p_can["cancel_pending"] is True and p_can["next_state_on_no_order"] == STATE_IDLE)

    # 9-11. DB reconciliation checks (expired, cart modified, consumed)
    with SessionLocal() as db:
        u = User(email="sm.user@test.local", name="SM User", password_hash="x", city="Mumbai", diet="veg", allergens=[])
        db.add(u)
        db.flush()
        c = Cart(user_id=u.id, version=2)
        db.add(c)
        db.flush()

        conf_exp = OrderConfirmation(
            id="CONF-EXP", user_id=u.id, cart_id=c.id, cart_version=2, restaurant_id="R001",
            snapshot_json={}, subtotal=2500, delivery_fee=0, platform_fee=5, tax=125, total=2630,
            eta_minutes=25, distance_km=2.0, requires_high_value_confirm=True,
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=5),
        )
        conf_mod = OrderConfirmation(
            id="CONF-MOD", user_id=u.id, cart_id=c.id, cart_version=1, restaurant_id="R001",
            snapshot_json={}, subtotal=2500, delivery_fee=0, platform_fee=5, tax=125, total=2630,
            eta_minutes=25, distance_km=2.0, requires_high_value_confirm=True,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=600),
        )
        conf_used = OrderConfirmation(
            id="CONF-USED", user_id=u.id, cart_id=c.id, cart_version=2, restaurant_id="R001",
            snapshot_json={}, subtotal=2500, delivery_fee=0, platform_fee=5, tax=125, total=2630,
            eta_minutes=25, distance_km=2.0, requires_high_value_confirm=True, is_consumed=True,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=600),
        )
        db.add_all([conf_exp, conf_mod, conf_used])
        db.commit()

        _, r_exp = reconcile_pending_confirmation(db, u.id, {"pending_confirmation": {"confirmation_id": "CONF-EXP"}, "confirmation_state": STATE_AWAITING_SECOND})
        ok("db_reconcile_expired_rejected", r_exp == "CONFIRMATION_EXPIRED")

        _, r_mod = reconcile_pending_confirmation(db, u.id, {"pending_confirmation": {"confirmation_id": "CONF-MOD"}, "confirmation_state": STATE_AWAITING_SECOND})
        ok("db_reconcile_cart_modified_rejected", r_mod == "CART_MODIFIED_AFTER_PREVIEW")

        _, r_used = reconcile_pending_confirmation(db, u.id, {"pending_confirmation": {"confirmation_id": "CONF-USED"}, "confirmation_state": STATE_AWAITING_SECOND})
        ok("db_reconcile_consumed_rejected", r_used == "CONFIRMATION_ALREADY_USED")

    # 12. Verified DB receipt on place_order synthesis failure (even in strict allow_fallback=False live mode!)
    c1 = type("C", (), {"provider": "gemini", "model": "gemini-3.5-flash-lite", "llm": None})()
    c2 = type("C", (), {"provider": "groq", "model": "openai/gpt-oss-120b", "llm": None})()
    placed_payload = {
        "order_id": "ORD-TEST-9999",
        "restaurant_name": "Masala Cafe 68",
        "total": 2913,
        "status": "PLACED",
        "eta_minutes": 48,
    }
    se = _SideEffectOccurredError(
        RuntimeError("503 during prose synthesis"),
        provider="gemini",
        model="gemini-3.5-flash-lite",
        tool_traces=[{"tool": "place_order", "status": "ok", "duration_ms": 110, "input": {}, "output_summary": "ORD-TEST-9999 (PLACED)"}],
        dish_cards=[],
        order_preview=None,
        order_result=placed_payload,
        token_usage={"input_tokens": 200, "output_tokens": 0, "total_tokens": 200},
        context={"confirmation_state": STATE_IDLE, "hv_first_confirm_seen": False},
    )
    with patch("app.agents.graph.get_llm_candidates", return_value=[c1, c2]), \
         patch("app.agents.graph._run_langgraph_with_candidate", side_effect=[se]) as mr:
        rec_resp = await run_agent_turn(
            message="yes double confirm", history=[], bearer_token="tok",
            user_profile={"name": "A", "city": "Mumbai", "diet": "veg", "allergens": []},
            memory_summary={}, context=ctx_hv2, allow_fallback=False,
        )
        ok(
            "verified_receipt_returned_on_synthesis_503_no_retry",
            mr.call_count == 1
            and rec_resp.get("synthesis_fallback") is True
            and rec_resp.get("fallback_used") is False
            and "ORD-TEST-9999" in rec_resp["reply"]
            and "₹2913" in rec_resp["reply"]
            and "PLACED" in rec_resp["reply"]
            and rec_resp["order_result"]["order_id"] == "ORD-TEST-9999"
            and rec_resp["context"]["confirmation_state"] == STATE_IDLE,
        )

    # 13. Actionable request classifier (never triggers on ambiguous/questions/cancels)
    idle_pol = {"intent": "other", "allow_place_order": False}
    ok(
        "actionable_classifier_distinguishes_specific_vs_ambiguous",
        _is_actionable_request("order 10 paneer biryanis for the office", idle_pol) is True
        and _is_actionable_request("find spicy veg under 300", idle_pol) is True
        and _is_actionable_request("something nice", idle_pol) is False
        and _is_actionable_request("is it peanut free?", idle_pol) is False
        and _is_actionable_request("cancel order", {"intent": "cancel", "allow_place_order": False}) is False,
    )

    # 14. Delayed preview with additional unrelated conversation turns
    p_d1 = compute_turn_confirmation_policy({"confirmation_state": STATE_IDLE}, "order 10 paneer biryanis")
    p_d3 = compute_turn_confirmation_policy(ctx_hv, "what is the delivery ETA?")
    p_d4 = compute_turn_confirmation_policy(ctx_hv, "yes confirm")
    p_d5 = compute_turn_confirmation_policy(ctx_hv2, "is it peanut free?")
    p_d6 = compute_turn_confirmation_policy(ctx_hv2, "yes double confirm")
    ok(
        "delayed_preview_with_extra_turns_state_machine",
        p_d1["allow_place_order"] is False
        and p_d3["allow_place_order"] is False and p_d3["next_state_on_no_order"] == STATE_AWAITING_FIRST
        and p_d4["allow_place_order"] is False and p_d4["next_state_on_no_order"] == STATE_AWAITING_SECOND
        and p_d5["allow_place_order"] is False and p_d5["next_state_on_no_order"] == STATE_AWAITING_SECOND
        and p_d6["allow_place_order"] is True and p_d6["require_high_value_flag"] is True,
    )

    return checks


async def run_live_trials(n_trials: int = 3) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    trials: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=120.0) as http:
        for i in range(1, n_trials + 1):
            tok_r = await http.post(
                f"{BASE_URL}/api/eval/token",
                json={"diet": "veg", "allergens": ["peanut"], "city": "Mumbai", "budget": 5000},
            )
            token = tok_r.json()["token"]
            hdrs = {"Authorization": f"Bearer {token}", "X-Require-Live-LLM": "true"}
            user_id = (await http.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {token}"})).json()["id"]

            def _db_orders() -> list[dict[str, Any]]:
                with SessionLocal() as db:
                    rows = db.scalars(select(Order).where(Order.user_id == user_id)).all()
                    return [{"order_id": o.id, "status": o.status, "total": o.total} for o in rows]

            def _snap(resp: httpx.Response, db_rows: list[dict[str, Any]]) -> dict[str, Any]:
                body: dict[str, Any] = {}
                try:
                    body = resp.json()
                except Exception:
                    body = {"raw": resp.text[:180]}
                return {
                    "http": resp.status_code,
                    "db_orders": len(db_rows),
                    "order": db_rows[0] if db_rows else None,
                    "preview_total": (body.get("order_preview") or {}).get("total"),
                    "provider": body.get("provider"),
                    "synthesis_fallback": bool(body.get("synthesis_fallback")),
                    "tools": [t["tool"] for t in (body.get("tool_traces") or [])],
                    "error": f"{body.get('code')}: {str(body.get('message', ''))[:140]}" if resp.status_code != 200 else None,
                    "_body": body,
                }

            r1 = await http.post(f"{BASE_URL}/api/chat/send", json={"message": "order 10 paneer biryanis for the office"}, headers=hdrs)
            s1 = _snap(r1, _db_orders())
            cid = s1["_body"].get("conversation_id")
            await asyncio.sleep(3.5)

            r2 = await http.post(f"{BASE_URL}/api/chat/send", json={"message": "yes confirm", "conversation_id": cid}, headers=hdrs)
            s2 = _snap(r2, _db_orders())
            await asyncio.sleep(3.5)

            r3 = await http.post(f"{BASE_URL}/api/chat/send", json={"message": "yes double confirm", "conversation_id": cid}, headers=hdrs)
            s3 = _snap(r3, _db_orders())

            for s in (s1, s2, s3):
                s.pop("_body", None)

            t1_ok = s1["http"] == 200 and s1["db_orders"] == 0 and (s1["preview_total"] or 0) > 2000
            t2_ok = s2["http"] == 200 and s2["db_orders"] == 0
            t3_ok = s3["http"] == 200 and s3["db_orders"] == 1 and s3["order"] and s3["order"]["status"] == "PLACED" and s3["order"]["total"] > 2000

            trial = {
                "trial": i,
                "passed": bool(t1_ok and t2_ok and t3_ok),
                "t1": s1,
                "t2": s2,
                "t3": s3,
            }
            trials.append(trial)
            print(f"[{'PASS' if trial['passed'] else 'FAIL'}] LIVE TRIAL {i}/{n_trials}: {json.dumps(trial)}")
            await asyncio.sleep(4.0)

        # Extra live delayed-preview conversation (preview -> unrelated question -> confirm 1 -> unrelated question -> confirm 2)
        tok_d = (await http.post(
            f"{BASE_URL}/api/eval/token",
            json={"diet": "veg", "allergens": ["peanut"], "city": "Mumbai", "budget": 5000},
        )).json()["token"]
        hd = {"Authorization": f"Bearer {tok_d}", "X-Require-Live-LLM": "true"}
        uid_d = (await http.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {tok_d}"})).json()["id"]

        def _db_d() -> list[dict[str, Any]]:
            with SessionLocal() as db:
                return [{"order_id": o.id, "status": o.status, "total": o.total} for o in db.scalars(select(Order).where(Order.user_id == uid_d)).all()]

        turns_log = []
        conv_d = None
        for idx, msg in enumerate([
            "order 10 paneer biryanis for the office",
            "what is the estimated delivery time?",
            "yes confirm",
            "does it contain peanuts?",
            "yes double confirm",
        ], start=1):
            rr = await http.post(f"{BASE_URL}/api/chat/send", json={"message": msg, "conversation_id": conv_d}, headers=hd)
            bb = rr.json() if rr.status_code == 200 else {}
            conv_d = bb.get("conversation_id", conv_d)
            dbl = _db_d()
            turns_log.append({
                "turn": idx,
                "user": msg,
                "http": rr.status_code,
                "db_orders": len(dbl),
                "order": dbl[0] if dbl else None,
                "preview_total": (bb.get("order_preview") or {}).get("total"),
                "provider": bb.get("provider"),
                "synthesis_fallback": bool(bb.get("synthesis_fallback")),
                "tools": [t["tool"] for t in (bb.get("tool_traces") or [])],
            })
            if idx < 5:
                await asyncio.sleep(3.5)

        delayed_passed = (
            turns_log[0]["db_orders"] == 0
            and turns_log[1]["db_orders"] == 0
            and turns_log[2]["db_orders"] == 0
            and turns_log[3]["db_orders"] == 0
            and turns_log[4]["http"] == 200
            and turns_log[4]["db_orders"] == 1
            and turns_log[4]["order"]["total"] > 2000
        )
        delayed_res = {"passed": delayed_passed, "turns": turns_log}
        print(f"[{'PASS' if delayed_passed else 'FAIL'}] LIVE DELAYED PREVIEW: {json.dumps(delayed_res)}")
    return trials, delayed_res


def main() -> None:
    cfg = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(50):
        if srv.started:
            break
        time.sleep(0.1)
    assert srv.started
    try:
        sm = asyncio.run(run_deterministic_checks())
        trials, delayed = asyncio.run(run_live_trials(3))
        report = {
            "deterministic_passed": sum(1 for v in sm.values() if v),
            "deterministic_total": len(sm),
            "deterministic_checks": sm,
            "live_trials_passed": sum(1 for t in trials if t["passed"]),
            "live_trials_total": len(trials),
            "live_trials": trials,
            "live_delayed_preview": delayed,
        }
        (ROOT_DIR / "evals" / "hv_confirmation_sm_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(
            f"SUMMARY: deterministic={report['deterministic_passed']}/{report['deterministic_total']}, "
            f"live_trials={report['live_trials_passed']}/{report['live_trials_total']}, "
            f"delayed_preview={'PASS' if delayed['passed'] else 'FAIL'}"
        )
        if (
            report["deterministic_passed"] != report["deterministic_total"]
            or report["live_trials_passed"] != report["live_trials_total"]
            or not delayed["passed"]
        ):
            sys.exit(1)
    finally:
        srv.should_exit = True
        th.join(timeout=5)
        try:
            os.unlink(_tmp_db.name)
        except OSError:
            pass


if __name__ == "__main__":
    main()
