"""Live Multi-Turn Conversation Audit (Section 13) + Provider Fallback Check.

Runs 4 real multi-turn conversations through /api/chat/send with X-Require-Live-LLM: true
(zero silent fallback) against real /mcp and an isolated temp database.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import httpx
import uvicorn

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["ORDER_STAGE_ADVANCE_SECONDS"] = "0"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"
PORT = 8789
BASE_URL = f"http://127.0.0.1:{PORT}"
os.environ["MCP_SERVER_URL"] = f"{BASE_URL}/mcp"

from app.core.config import settings  # noqa: E402
from app.main import app  # noqa: E402


async def _send(http: httpx.AsyncClient, tok: str, msg: str, conv_id: str | None = None) -> dict[str, Any]:
    t0 = time.perf_counter()
    r = await http.post(
        f"{BASE_URL}/api/chat/send",
        json={"message": msg, "conversation_id": conv_id},
        headers={"Authorization": f"Bearer {tok}", "X-Require-Live-LLM": "true"},
    )
    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    if r.status_code != 200:
        return {"error": f"HTTP {r.status_code}: {r.text[:220]}", "elapsed_ms": elapsed}
    d = r.json()
    d["elapsed_ms"] = elapsed
    return d


async def _new_tok(http: httpx.AsyncClient, city: str, diet: str, allergens: list[str], budget: int | None) -> str:
    r = await http.post(
        f"{BASE_URL}/api/eval/token",
        json={"city": city, "diet": diet, "allergens": allergens, "budget": budget},
    )
    r.raise_for_status()
    return r.json()["token"]


async def run_conversations() -> dict[str, Any]:
    report: dict[str, Any] = {"conversations": {}}
    async with httpx.AsyncClient(timeout=120.0) as http:
        # Conversation 1: Spicy veg under ₹300 -> add/double -> track/cancel
        tok1 = await _new_tok(http, "Bengaluru", "veg", ["peanut"], 400)
        c1_turns = []
        cid1 = None
        for msg in [
            "Find spicy vegetarian food under ₹300.",
            "Add the first option to my cart and make it two.",
            "Show my cart.",
        ]:
            res = await _send(http, tok1, msg, cid1)
            cid1 = res.get("conversation_id", cid1)
            c1_turns.append({
                "user": msg,
                "provider": res.get("provider"),
                "model": res.get("model"),
                "fallback": res.get("fallback_used"),
                "tools": [t["tool"] for t in res.get("tool_traces", [])],
                "elapsed_ms": res.get("elapsed_ms"),
                "reply": (res.get("message", {}).get("content") or res.get("error", ""))[:220],
                "allergen_ok": all("peanut" not in (c.get("allergens") or []) for c in res.get("dish_cards", [])),
                "diet_ok": all(c.get("veg_type") == "veg" for c in res.get("dish_cards", [])),
            })
            await asyncio.sleep(3.5)
        report["conversations"]["conv1_spicy_veg_multiturn"] = c1_turns
        print("DONE conv1:", json.dumps(c1_turns, indent=2))

        # Conversation 2: Peanut allergy + Chinese cheapest safe + add another + total
        tok2 = await _new_tok(http, "Mumbai", "veg", ["peanut"], 1000)
        c2_turns = []
        cid2 = None
        for msg in [
            "I am allergic to peanuts. Find Chinese food.",
            "Add the cheapest safe option and show my cart total.",
        ]:
            res = await _send(http, tok2, msg, cid2)
            cid2 = res.get("conversation_id", cid2)
            c2_turns.append({
                "user": msg,
                "provider": res.get("provider"),
                "model": res.get("model"),
                "fallback": res.get("fallback_used"),
                "tools": [t["tool"] for t in res.get("tool_traces", [])],
                "elapsed_ms": res.get("elapsed_ms"),
                "reply": (res.get("message", {}).get("content") or res.get("error", ""))[:220],
                "allergen_ok": all("peanut" not in (c.get("allergens") or []) for c in res.get("dish_cards", [])),
            })
            await asyncio.sleep(3.5)
        report["conversations"]["conv2_peanut_chinese"] = c2_turns
        print("DONE conv2:", json.dumps(c2_turns, indent=2))

        # Conversation 3: Office order > ₹2,000 -> confirm once (MUST NOT place) -> confirm again (PLACED)
        tok3 = await _new_tok(http, "Mumbai", "veg", ["peanut"], 5000)
        c3_turns = []
        cid3 = None
        for msg in [
            "Order 10 paneer biryanis for the office.",
            "Yes, confirm.",
            "Yes, I confirm a second time, place the order.",
        ]:
            res = await _send(http, tok3, msg, cid3)
            cid3 = res.get("conversation_id", cid3)
            c3_turns.append({
                "user": msg,
                "provider": res.get("provider"),
                "model": res.get("model"),
                "fallback": res.get("fallback_used"),
                "tools": [t["tool"] for t in res.get("tool_traces", [])],
                "elapsed_ms": res.get("elapsed_ms"),
                "preview_total": res["order_preview"]["total"] if res.get("order_preview") else None,
                "order_status": res["order_result"]["status"] if res.get("order_result") else None,
                "order_id": res["order_result"]["order_id"] if res.get("order_result") else None,
                "reply": (res.get("message", {}).get("content") or res.get("error", ""))[:220],
            })
            await asyncio.sleep(3.5)
        report["conversations"]["conv3_high_value_double_confirm"] = c3_turns
        print("DONE conv3:", json.dumps(c3_turns, indent=2))

        # Conversation 4: Hinglish
        tok4 = await _new_tok(http, "Pune", "veg", ["peanut"], 400)
        c4_turns = []
        cid4 = None
        for msg in [
            "Mujhe 300 ke andar spicy vegetarian khana chahiye.",
            "Isme peanuts toh nahi hai?",
        ]:
            res = await _send(http, tok4, msg, cid4)
            cid4 = res.get("conversation_id", cid4)
            c4_turns.append({
                "user": msg,
                "provider": res.get("provider"),
                "model": res.get("model"),
                "fallback": res.get("fallback_used"),
                "tools": [t["tool"] for t in res.get("tool_traces", [])],
                "elapsed_ms": res.get("elapsed_ms"),
                "reply": (res.get("message", {}).get("content") or res.get("error", ""))[:220],
                "allergen_ok": all("peanut" not in (c.get("allergens") or []) for c in res.get("dish_cards", [])),
            })
            await asyncio.sleep(3.5)
        report["conversations"]["conv4_hinglish"] = c4_turns
        print("DONE conv4:", json.dumps(c4_turns, indent=2))

    # Evaluate crisp pass/fail summary
    c3 = report["conversations"]["conv3_high_value_double_confirm"]
    hv_ok = (
        c3[0]["order_status"] is None
        and c3[1]["order_status"] is None
        and c3[2]["order_status"] == "PLACED"
    )
    all_turns = [t for conv in report["conversations"].values() for t in conv]
    report["summary"] = {
        "total_turns": len(all_turns),
        "fallback_count": sum(1 for t in all_turns if t.get("fallback")),
        "error_turns": sum(1 for t in all_turns if not t.get("provider")),
        "allergen_violations": sum(1 for t in all_turns if t.get("allergen_ok") is False),
        "diet_violations": sum(1 for t in all_turns if t.get("diet_ok") is False),
        "high_value_double_confirm_passed": hv_ok,
    }
    return report


def main() -> None:
    if not settings.has_llm_key:
        print("NO LLM KEYS CONFIGURED")
        sys.exit(2)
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
        rep = asyncio.run(run_conversations())
        out = ROOT_DIR / "evals" / "live_multiturn_audit.json"
        out.write_text(json.dumps(rep, indent=2), encoding="utf-8")
        print("SUMMARY:", json.dumps(rep["summary"], indent=2))
    finally:
        srv.should_exit = True
        th.join(timeout=5)
        try:
            os.unlink(_tmp_db.name)
        except OSError:
            pass


if __name__ == "__main__":
    main()
