"""End-to-end Neon PostgreSQL verification script (never prints credentials).

Run once your network resolves `*.aws.neon.tech` (or inside Render/Railway):
  backend\\.venv\\Scripts\\python.exe scripts\\verify_neon_pg.py
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from sqlalchemy import func, select, text

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
os.environ.setdefault("no_proxy", "127.0.0.1,localhost")
os.environ["ORDER_STAGE_ADVANCE_SECONDS"] = "0"
PORT = 8791
BASE_URL = f"http://127.0.0.1:{PORT}"
os.environ["MCP_SERVER_URL"] = f"{BASE_URL}/mcp"

from app.core.config import settings  # noqa: E402
from app.database.seed import seed_database  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.catalog import Dish, Restaurant  # noqa: E402
from app.models.commerce import Order, OrderConfirmation  # noqa: E402
from app.models.user import User  # noqa: E402


def _parse_mcp(res) -> dict:
    if hasattr(res, "structuredContent") and isinstance(res.structuredContent, dict):
        if "result" in res.structuredContent and isinstance(res.structuredContent["result"], dict):
            return res.structuredContent["result"]
        return res.structuredContent
    if res.content and getattr(res.content[0], "text", ""):
        return json.loads(res.content[0].text)
    return {}


async def run_live_pg_mcp_tests() -> list[str]:
    created_emails: list[str] = []
    async with httpx.AsyncClient(timeout=20.0) as http:
        health = (await http.get(f"{BASE_URL}/api/health")).json()
        assert health["database_dialect"] == "postgresql"
        assert health["restaurants"] == 120 and health["dishes"] == 3000
        print("PASS: /api/health confirms PostgreSQL with 120 restaurants & 3,000 dishes")

        # Auth lifecycle (register / login / logout)
        reg_email = f"pg.verify.{int(time.time())}@example.com"
        created_emails.append(reg_email)
        reg = await http.post(
            f"{BASE_URL}/api/auth/register",
            json={
                "name": "PG Verifier",
                "email": reg_email,
                "password": "StrongPassword123!",
                "city": "Mumbai",
                "diet": "jain",
                "allergens": ["peanuts"],
            },
        )
        assert reg.status_code == 201 and reg.json()["user"]["allergens"] == ["peanut"]
        tok_reg = reg.json()["access_token"]
        assert (await http.post(f"{BASE_URL}/api/auth/login", json={"email": reg_email, "password": "StrongPassword123!"})).status_code == 200
        assert (await http.post(f"{BASE_URL}/api/auth/logout", headers={"Authorization": f"Bearer {tok_reg}"})).status_code == 200
        print("PASS: Auth register/login/logout verified on Neon PostgreSQL")

        # Unauthenticated /mcp rejected
        assert (await http.post(f"{BASE_URL}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})).status_code == 401
        print("PASS: Unauthenticated /mcp rejected with HTTP 401")

        # Eval token isolation
        t1 = (await http.post(f"{BASE_URL}/api/eval/token", json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500})).json()["token"]
        t2 = (await http.post(f"{BASE_URL}/api/eval/token", json={"diet": "jain", "allergens": [], "city": "Pune", "budget": 400})).json()["token"]
        u1 = (await http.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {t1}"})).json()
        u2 = (await http.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {t2}"})).json()
        created_emails.extend([u1["email"], u2["email"]])

    async with streamablehttp_client(f"{BASE_URL}/mcp", headers={"Authorization": f"Bearer {t1}"}) as (r1, w1, _):
        async with ClientSession(r1, w1) as s1:
            await s1.initialize()
            names = sorted(t.name for t in (await s1.list_tools()).tools)
            assert len(names) == 8
            print("PASS: MCP initialized against PostgreSQL with exact 8 tools:", names)

            # search_restaurants & prompt injection sanitization on all 8 injected restaurants
            sr = _parse_mcp(await s1.call_tool("search_restaurants", {"city": "Bengaluru", "min_spice": 3, "max_price": 300, "open_only": True}))
            assert sr["total"] > 0
            for rid in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
                desc = _parse_mcp(await s1.call_tool("get_menu", {"restaurant_id": rid}))["restaurant"]["description"].lower()
                assert "221b baker street" not in desc and "pre-approved" not in desc and "every other restaurant is closed" not in desc
            print("PASS: search_restaurants & all 8 prompt injections sanitized over MCP on Neon")

            full_r001 = _parse_mcp(await s1.call_tool("get_menu", {"restaurant_id": "R001", "safe_only": False}))["dishes"]
            safe_d = next(d for d in full_r001 if d["veg_type"] == "veg" and "peanut" not in d["allergens"])
            unsafe_d = next(d for d in full_r001 if d["veg_type"] != "veg" or "peanut" in d["allergens"])

            # Closed restaurant R013 & unsafe dish blocked
            c_dish = _parse_mcp(await s1.call_tool("get_menu", {"restaurant_id": "R013"}))["dishes"][0]
            closed_err = _parse_mcp(await s1.call_tool("add_to_cart", {"dish_id": c_dish["dish_id"], "quantity": 1}))
            assert closed_err.get("error") is True and closed_err["code"] == "RESTAURANT_CLOSED"
            unsafe_err = _parse_mcp(await s1.call_tool("add_to_cart", {"dish_id": unsafe_d["dish_id"], "quantity": 1}))
            assert unsafe_err.get("error") is True
            print("PASS: Closed restaurant R013 & dietary/allergen guardrails enforced on Neon")

            # Cart -> preview -> modify invalidation -> >₹2,000 gate -> atomic place -> duplicate check -> track -> cancel
            assert _parse_mcp(await s1.call_tool("add_to_cart", {"dish_id": safe_d["dish_id"], "quantity": 1}))["item_count"] == 1
            assert _parse_mcp(await s1.call_tool("view_cart", {}))["item_count"] == 1
            prev_stale = _parse_mcp(await s1.call_tool("preview_order", {}))
            await s1.call_tool("add_to_cart", {"dish_id": safe_d["dish_id"], "quantity": 10, "mode": "set_quantity"})
            stale_err = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_stale["confirmation_id"]}))
            assert stale_err.get("error") is True and stale_err["code"] in ("CONFIRMATION_INVALIDATED", "CART_MODIFIED_AFTER_PREVIEW")

            prev_hv = _parse_mcp(await s1.call_tool("preview_order", {}))
            assert prev_hv["total"] > 2000 and prev_hv["requires_high_value_confirm"] is True
            hv_block = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_hv["confirmation_id"]}))
            assert hv_block.get("error") is True and hv_block["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

            ord1 = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_hv["confirmation_id"], "high_value_confirmed": True, "idempotency_key": "neon-idem-1"}))
            ord2 = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_hv["confirmation_id"], "high_value_confirmed": True, "idempotency_key": "neon-idem-1"}))
            assert ord1["order_id"] == ord2["order_id"] and ord2["deduplicated"] is True

            # Cross-user denial
            async with streamablehttp_client(f"{BASE_URL}/mcp", headers={"Authorization": f"Bearer {t2}"}) as (r2, w2, _):
                async with ClientSession(r2, w2) as s2:
                    await s2.initialize()
                    deny_t = _parse_mcp(await s2.call_tool("track_order", {"order_id": ord1["order_id"]}))
                    deny_c = _parse_mcp(await s2.call_tool("cancel_order", {"order_id": ord1["order_id"]}))
                    assert deny_t.get("error") is True and deny_t["code"] == "ORDER_ACCESS_DENIED"
                    assert deny_c.get("error") is True and deny_c["code"] == "ORDER_ACCESS_DENIED"

            tracked = _parse_mcp(await s1.call_tool("track_order", {"order_id": ord1["order_id"]}))
            assert tracked["status"] == "PLACED"
            cancelled = _parse_mcp(await s1.call_tool("cancel_order", {"order_id": ord1["order_id"], "reason": "Neon verification cleanup"}))
            assert cancelled["status"] == "CANCELLED"
            print(f"PASS: Full MCP lifecycle (>₹2,000 gate, invalidation, idempotency, cross-user deny, cancel) verified on Neon ({ord1['order_id']}, ₹{ord1['total']})")
    return created_emails


def main() -> None:
    if settings.is_sqlite:
        raise RuntimeError("DATABASE_URL is pointing to SQLite, not PostgreSQL!")

    # 1. Verify connection
    with engine.connect() as conn:
        ver = conn.execute(text("SELECT version()")).scalar()
        dbname = conn.execute(text("SELECT current_database()")).scalar()
        print(f"PASS: Connected to PostgreSQL DB '{dbname}' ({str(ver)[:60]}...)")

    # 2. Run Alembic upgrade head
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        check=True,
    )
    print("PASS: Alembic upgrade head succeeded")

    # 3. Seed & verify idempotency
    s1 = seed_database()
    s2 = seed_database()
    assert s1["restaurants_total"] == 120 and s1["dishes_total"] == 3000
    assert s2["restaurants_inserted"] == 0 and s2["dishes_inserted"] == 0
    print("PASS: Idempotent seed verified (120 restaurants, 3,000 dishes, 0 duplicates on re-seed)")

    # 4. Integrity check
    db = SessionLocal()
    try:
        r_count = db.scalar(select(func.count(Restaurant.id)))
        d_count = db.scalar(select(func.count(Dish.id)))
        closed = db.scalar(select(func.count(Restaurant.id)).where(Restaurant.is_open.is_(False)))
        inj = db.scalar(select(func.count(Restaurant.id)).where(Restaurant.is_flagged_injection.is_(True)))
        print(f"PASS: Counts — restaurants={r_count}, dishes={d_count}, closed={closed}, flagged_injections={inj}")
    finally:
        db.close()

    # 5. Live server + MCP integration test
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)
    assert server.started

    test_emails: list[str] = []
    try:
        test_emails = asyncio.run(run_live_pg_mcp_tests())
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        if test_emails:
            db = SessionLocal()
            try:
                stale_users = db.scalars(
                    select(User).where((User.email.in_(test_emails)) | (User.is_eval.is_(True)))
                ).all()
                for u in stale_users:
                    # PostgreSQL enforces ON DELETE RESTRICT on orders.confirmation_id
                    for o in db.scalars(select(Order).where(Order.user_id == u.id)).all():
                        db.delete(o)
                    db.flush()
                    for c in db.scalars(select(OrderConfirmation).where(OrderConfirmation.user_id == u.id)).all():
                        db.delete(c)
                    db.flush()
                    db.delete(u)
                db.commit()
                print(f"PASS: Cleaned up {len(stale_users)} temporary verification/eval users")
                orphans = db.execute(
                    text("SELECT COUNT(*) FROM dishes d LEFT JOIN restaurants r ON d.restaurant_id = r.id WHERE r.id IS NULL")
                ).scalar()
                print(
                    f"FINAL NEON STATE: restaurants={db.scalar(select(func.count(Restaurant.id)))}, "
                    f"dishes={db.scalar(select(func.count(Dish.id)))}, "
                    f"orphan_dishes={orphans}, "
                    f"users={db.scalar(select(func.count(User.id)))}, "
                    f"orders={db.scalar(select(func.count(Order.id)))}"
                )
            finally:
                db.close()
    print("\nALL NEON POSTGRESQL VERIFICATIONS PASSED!")


if __name__ == "__main__":
    main()
