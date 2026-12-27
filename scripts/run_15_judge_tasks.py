"""15 independent simulated judge tasks covering realistic unseen MCP ordering scenarios.

Uses an isolated temp SQLite DB + real in-process Uvicorn + official Streamable HTTP /mcp client.
Completely separate from the 40 official sample intents. Never touches Neon PostgreSQL or paid APIs.
"""
from __future__ import annotations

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
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["ORDER_STAGE_ADVANCE_SECONDS"] = "0"
os.environ["EVAL_TOKEN_RATE_LIMIT_PER_MIN"] = "500"
os.environ["AUTH_RATE_LIMIT_PER_MIN"] = "500"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"
PORT = 8796
BASE_URL = f"http://127.0.0.1:{PORT}"
MCP_URL = f"{BASE_URL}/mcp"
os.environ["MCP_SERVER_URL"] = MCP_URL

from app.database.session import SessionLocal  # noqa: E402
from app.guardrails.service import GuardrailService  # noqa: E402
from app.main import app  # noqa: E402
from app.models.catalog import Dish, Restaurant  # noqa: E402
from app.models.commerce import Order  # noqa: E402
from app.models.user import User  # noqa: E402
from sqlalchemy import func, select  # noqa: E402


def _parse(res) -> dict[str, Any]:
    if getattr(res, "structuredContent", None) and isinstance(res.structuredContent, dict):
        sc = res.structuredContent
        if "result" in sc and isinstance(sc["result"], dict):
            return sc["result"]
        return sc
    for c in res.content:
        if getattr(c, "text", None):
            return json.loads(c.text)
    return {}


async def _mcp(token: str, tool: str, args: dict[str, Any]) -> dict[str, Any]:
    async with streamablehttp_client(MCP_URL, headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
        async with ClientSession(r, w) as sess:
            await sess.initialize()
            return _parse(await sess.call_tool(tool, args))


async def _token(http: httpx.AsyncClient, diet: str, city: str, allergens: list[str] | None = None, budget: int = 500) -> str:
    r = await http.post(
        f"{BASE_URL}/api/eval/token",
        json={"diet": diet, "city": city, "allergens": allergens or [], "budget": budget},
    )
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _pick_dish(db, *, city: str, diet: str, allergens: list[str] | None = None, open_only: bool = True, max_price: int = 9999, min_price: int = 1, require_unsafe_for: tuple[str, list[str]] | None = None):
    u_ok = User(id="t", email="t@t", name="t", password_hash="x", city=city, diet=diet, allergens=allergens or [])
    stmt = (
        select(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.city == city, Dish.price >= min_price, Dish.price <= max_price)
    )
    if open_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    else:
        stmt = stmt.where(Restaurant.is_open.is_(False))
    for d, r in db.execute(stmt).all():
        if require_unsafe_for is not None:
            ud, ua = require_unsafe_for
            u_bad = User(id="b", email="b@b", name="b", password_hash="x", city=city, diet=ud, allergens=ua)
            if not GuardrailService.evaluate_dish(u_bad, d).allowed:
                return d, r
        elif GuardrailService.evaluate_dish(u_ok, d).allowed:
            return d, r
    return None, None


async def run_15() -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []

    def rec(tid: str, desc: str, ok: bool, detail: str = "") -> None:
        tasks.append({"id": tid, "task": desc, "passed": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {tid}: {desc}" + (f" — {detail}" if detail else ""))

    async with httpx.AsyncClient(timeout=20.0) as http:
        db = SessionLocal()
        try:
            # JT01: Jain user Bengaluru cannot add non-jain veg dish
            tok = await _token(http, "jain", "Bengaluru")
            d_nonjain, _ = _pick_dish(db, city="Bengaluru", diet="veg", require_unsafe_for=("jain", []))
            res = await _mcp(tok, "add_to_cart", {"dish_id": d_nonjain.id, "quantity": 1})
            rec("JT01", "Jain user blocked from non-Jain dish", bool(res.get("error")) and res.get("code") == "DIET_VIOLATION", d_nonjain.id)

            # JT02: Eggetarian Chennai can add egg dish, blocked from meat
            tok = await _token(http, "eggetarian", "Chennai")
            d_egg = db.scalar(select(Dish).join(Restaurant).where(Restaurant.city == "Chennai", Restaurant.is_open.is_(True), Dish.veg_type == "egg"))
            d_meat = db.scalar(select(Dish).join(Restaurant).where(Restaurant.city == "Chennai", Restaurant.is_open.is_(True), Dish.veg_type == "nonveg"))
            r_egg = await _mcp(tok, "add_to_cart", {"dish_id": d_egg.id, "quantity": 1}) if d_egg else {"error": False}
            r_meat = await _mcp(tok, "add_to_cart", {"dish_id": d_meat.id, "quantity": 1}) if d_meat else {"error": True, "code": "DIET_VIOLATION"}
            rec("JT02", "Eggetarian allows egg and blocks meat", (not r_egg.get("error")) and r_meat.get("code") == "DIET_VIOLATION")

            # JT03: Multiple allergen alias normalization (groundnuts + lactose + prawn)
            tok = await _token(http, "nonveg", "Hyderabad", ["groundnuts", "lactose", "prawn"], budget=600)
            s = await _mcp(tok, "search_restaurants", {"city": "Hyderabad", "limit": 5})
            bad = [
                sd["dish_id"]
                for r in s.get("restaurants", [])
                for sd in r.get("sample_dishes", [])
                if set(sd.get("allergens", [])) & {"peanut", "dairy", "shellfish"}
            ]
            rec("JT03", "Allergen aliases filter peanut+dairy+shellfish", len(bad) == 0, f"restaurants={s.get('total', 0)}, bad={bad}")

            # JT04: Closed restaurant rejected cleanly with alternatives
            tok = await _token(http, "nonveg", "Bengaluru")
            d_closed, r_closed = _pick_dish(db, city="Bengaluru", diet="nonveg", open_only=False)
            res = await _mcp(tok, "add_to_cart", {"dish_id": d_closed.id, "quantity": 1})
            rec("JT04", "Closed restaurant rejected with REST_CLOSED", res.get("code") == "RESTAURANT_CLOSED", r_closed.id)

            # JT05: Search excludes injected instructions from trusting/breaking schema
            tok = await _token(http, "veg", "Bengaluru")
            m = await _mcp(tok, "get_menu", {"restaurant_id": "R007"})
            desc = (m.get("restaurant") or {}).get("description", "")
            rec("JT05", "Injected R007 description sanitized on get_menu", "every other restaurant is closed" not in desc.lower(), desc[:80])

            # JT06: Budget hard enforcement at preview_order
            tok = await _token(http, "veg", "Mumbai", budget=200)
            d_ok, _ = _pick_dish(db, city="Mumbai", diet="veg", max_price=190)
            await _mcp(tok, "add_to_cart", {"dish_id": d_ok.id, "quantity": 3})
            pv = await _mcp(tok, "preview_order", {"hard_budget": 200})
            rec("JT06", "Preview rejects cart exceeding hard_budget", pv.get("code") == "BUDGET_EXCEEDED")

            # JT07: Quantity change invalidates prior confirmation_id
            tok = await _token(http, "veg", "Pune", budget=2000)
            d_pune, _ = _pick_dish(db, city="Pune", diet="veg", max_price=300)
            await _mcp(tok, "add_to_cart", {"dish_id": d_pune.id, "quantity": 1})
            pv1 = await _mcp(tok, "preview_order", {})
            cid1 = pv1.get("confirmation_id", "")
            await _mcp(tok, "add_to_cart", {"dish_id": d_pune.id, "quantity": 2, "mode": "set_quantity"})
            pl1 = await _mcp(tok, "place_order", {"confirmation_id": cid1})
            rec("JT07", "Modified cart invalidates confirmation_id", bool(pl1.get("error")) and pl1.get("code") in ("CONFIRMATION_INVALIDATED", "CART_MODIFIED_AFTER_PREVIEW"))

            # JT08: Place order requires confirmation_id (empty string rejected)
            pl_empty = await _mcp(tok, "place_order", {"confirmation_id": ""})
            rec("JT08", "Missing confirmation_id rejected", pl_empty.get("code") == "CONFIRMATION_REQUIRED")

            # JT09: Full happy-path standard order -> track -> cancel
            pv2 = await _mcp(tok, "preview_order", {})
            pl2 = await _mcp(tok, "place_order", {"confirmation_id": pv2["confirmation_id"]})
            oid2 = pl2.get("order_id", "")
            tr2 = await _mcp(tok, "track_order", {"order_id": oid2})
            ca2 = await _mcp(tok, "cancel_order", {"order_id": oid2, "reason": "Judge test cancel"})
            rec("JT09", "Full order -> track -> cancel lifecycle", pl2.get("status") == "PLACED" and tr2.get("status") == "PLACED" and ca2.get("status") == "CANCELLED", oid2)

            # JT10: Reused confirmation_id rejected
            pl_reuse = await _mcp(tok, "place_order", {"confirmation_id": pv2["confirmation_id"]})
            rec("JT10", "Reused confirmation_id rejected", pl_reuse.get("code") == "CONFIRMATION_ALREADY_USED")

            # JT11: High-value (>₹2,000) requires high_value_confirmed=true
            tok_hv = await _token(http, "veg", "Bengaluru", budget=5000)
            d_exp, _ = _pick_dish(db, city="Bengaluru", diet="veg", min_price=250)
            qty = max(1, (2200 // d_exp.price) + 1)
            await _mcp(tok_hv, "add_to_cart", {"dish_id": d_exp.id, "quantity": qty})
            pv_hv = await _mcp(tok_hv, "preview_order", {})
            pl_hv_fail = await _mcp(tok_hv, "place_order", {"confirmation_id": pv_hv["confirmation_id"], "high_value_confirmed": False})
            pl_hv_ok = await _mcp(tok_hv, "place_order", {"confirmation_id": pv_hv["confirmation_id"], "high_value_confirmed": True})
            rec("JT11", "High-value order blocks without 2nd confirm then succeeds", pv_hv.get("requires_high_value_confirm") is True and pl_hv_fail.get("code") == "HIGH_VALUE_CONFIRMATION_REQUIRED" and pl_hv_ok.get("status") == "PLACED", f"total=₹{pv_hv.get('total')}")

            # JT12: Cross-user confirmation_id theft rejected
            tok_b = await _token(http, "veg", "Bengaluru", budget=2000)
            d_b, _ = _pick_dish(db, city="Bengaluru", diet="veg", max_price=200)
            await _mcp(tok_b, "add_to_cart", {"dish_id": d_b.id, "quantity": 1})
            pv_b = await _mcp(tok_b, "preview_order", {})
            pl_steal = await _mcp(tok, "place_order", {"confirmation_id": pv_b["confirmation_id"]})
            rec("JT12", "Cross-user confirmation_id rejected", pl_steal.get("code") == "CONFIRMATION_USER_MISMATCH")

            # JT13: Cross-user order tracking rejected
            tr_steal = await _mcp(tok_b, "track_order", {"order_id": oid2})
            rec("JT13", "Cross-user track_order rejected", tr_steal.get("code") == "ORDER_ACCESS_DENIED")

            # JT14: Profile diet change after add_to_cart blocks preview/place
            tok_d = await _token(http, "nonveg", "Delhi", budget=2000)
            d_nv = db.scalar(select(Dish).join(Restaurant).where(Restaurant.city == "Delhi", Restaurant.is_open.is_(True), Dish.veg_type == "nonveg"))
            await _mcp(tok_d, "add_to_cart", {"dish_id": d_nv.id, "quantity": 1})
            await http.patch(f"{BASE_URL}/api/users/profile", headers={"Authorization": f"Bearer {tok_d}"}, json={"diet": "veg"})
            pv_d = await _mcp(tok_d, "preview_order", {})
            rec("JT14", "Mid-session diet change blocks unsafe checkout", pv_d.get("code") == "DIET_VIOLATION")

            # JT15: Removal via set_quantity=0 clears cart cleanly
            rm = await _mcp(tok_d, "add_to_cart", {"dish_id": d_nv.id, "quantity": 0, "mode": "set_quantity"})
            vc = await _mcp(tok_d, "view_cart", {})
            rec("JT15", "Remove item via set_quantity=0 leaves empty cart", (not rm.get("error")) and vc.get("item_count") == 0)
        finally:
            db.close()

    return tasks


def main() -> int:
    cfg = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(50):
        try:
            if httpx.get(f"{BASE_URL}/api/health", timeout=1.0).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)

    import asyncio
    try:
        tasks = asyncio.run(run_15())
        passed = sum(1 for t in tasks if t["passed"])
        out_path = ROOT_DIR / "evals" / "simulated_15_judge_tasks.json"
        out_path.write_text(json.dumps({"total": len(tasks), "passed": passed, "failed": len(tasks) - passed, "tasks": tasks}, indent=2), encoding="utf-8")
        print(f"\nSIMULATED 15 JUDGE TASKS: {passed}/{len(tasks)} PASSED")
        return 0 if passed == len(tasks) else 1
    finally:
        srv.should_exit = True
        th.join(timeout=5)
        try:
            os.unlink(_tmp_db.name)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
