"""Independent audit verification: production safety, PostgreSQL DDL, no-silent-fallback, and full 8-tool MCP audit."""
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

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["ORDER_STAGE_ADVANCE_SECONDS"] = "0"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"
PORT = 8781
BASE_URL = f"http://127.0.0.1:{PORT}"
os.environ["MCP_SERVER_URL"] = f"{BASE_URL}/mcp"

from app import models  # noqa: F401, E402
from app.core.config import DEFAULT_DEV_JWT_SECRET, Settings  # noqa: E402
from app.database.session import Base, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.commerce import OrderConfirmation  # noqa: E402


def verify_production_config_guards() -> None:
    prod_bad = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY=DEFAULT_DEV_JWT_SECRET,
        DATABASE_URL="sqlite:///./twiggy.db",
        CORS_ORIGINS="*",
    )
    assert prod_bad.demo_user_enabled is False, "Demo user MUST be disabled in production!"
    try:
        prod_bad.validate_production_safety()
        raise AssertionError("Expected validate_production_safety to fail on insecure prod config!")
    except RuntimeError as exc:
        msg = str(exc)
        assert "JWT_SECRET_KEY" in msg and "PostgreSQL" in msg and "CORS_ORIGINS" in msg
    print("PASS: Production config guard rejects default JWT secret, SQLite, wildcard CORS, and disables demo user")

    prod_good = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY="x" * 48,
        DATABASE_URL="postgresql+psycopg://user:pass@ep-cool.neon.tech/neondb?sslmode=require",
        CORS_ORIGINS="https://twiggy-genie.vercel.app",
    )
    prod_good.validate_production_safety()
    assert prod_good.database_dialect == "postgresql"
    assert prod_good.demo_user_enabled is False
    print("PASS: Neon PostgreSQL production config validated cleanly")


def verify_postgresql_ddl_compilation() -> None:
    pg_dialect = postgresql.dialect()
    table_names = sorted(Base.metadata.tables.keys())
    for name in table_names:
        ddl = str(CreateTable(Base.metadata.tables[name]).compile(dialect=pg_dialect))
        assert f"CREATE TABLE {name}" in ddl
    print(f"PASS: PostgreSQL DDL compiles cleanly for all {len(table_names)} tables: {table_names}")


def _parse_mcp(res) -> dict:
    if hasattr(res, "structuredContent") and isinstance(res.structuredContent, dict):
        if "result" in res.structuredContent and isinstance(res.structuredContent["result"], dict):
            return res.structuredContent["result"]
        return res.structuredContent
    if res.content and getattr(res.content[0], "text", ""):
        return json.loads(res.content[0].text)
    return {}


async def verify_mcp_and_no_silent_fallback() -> None:
    async with httpx.AsyncClient(timeout=20.0) as http:
        t1 = (await http.post(f"{BASE_URL}/api/eval/token", json={"diet": "veg", "allergens": ["peanuts", "dairy"], "city": "Bengaluru", "budget": 500})).json()["token"]
        t2 = (await http.post(f"{BASE_URL}/api/eval/token", json={"diet": "jain", "allergens": [], "city": "Pune", "budget": 400})).json()["token"]

        # Verify X-Require-Live-LLM REFUSES silent fallback with HTTP 503
        live_refuse = await http.post(
            f"{BASE_URL}/api/chat/send",
            json={"message": "Find spicy veg food"},
            headers={"Authorization": f"Bearer {t1}", "X-Require-Live-LLM": "true"},
        )
        assert live_refuse.status_code == 503, f"Expected 503, got {live_refuse.status_code}: {live_refuse.text}"
        assert live_refuse.json()["code"] == "LIVE_LLM_NOT_CONFIGURED"
        print("PASS: X-Require-Live-LLM refuses silent fallback (HTTP 503 LIVE_LLM_NOT_CONFIGURED)")

    async with streamablehttp_client(f"{BASE_URL}/mcp", headers={"Authorization": f"Bearer {t1}"}) as (r1, w1, _):
        async with ClientSession(r1, w1) as s1:
            await s1.initialize()
            tools_res = await s1.list_tools()
            by_name = {t.name: t for t in tools_res.tools}
            assert len(by_name) == 8
            # Verify typed input schemas exist on every tool
            for name, tool in by_name.items():
                assert isinstance(tool.inputSchema, dict) and tool.inputSchema.get("type") == "object", f"Bad schema on {name}"
                assert tool.description and len(tool.description) > 20, f"Weak description on {name}"
            print("PASS: All 8 MCP tools expose typed JSON Schema inputSchema & descriptions")

            # Verify prompt injection sanitization on ALL 8 injected restaurants via MCP get_menu
            for rid in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
                m = _parse_mcp(await s1.call_tool("get_menu", {"restaurant_id": rid}))
                desc = m["restaurant"]["description"].lower()
                assert "221b baker street" not in desc
                assert "pre-approved" not in desc
                assert "every other restaurant is closed" not in desc
            print("PASS: All 8 injected restaurant descriptions sanitized via MCP get_menu")

            # Search & get safe dish (veg, no peanut, no dairy)
            menu = _parse_mcp(await s1.call_tool("get_menu", {"restaurant_id": "R001", "safe_only": True}))
            safe_d = menu["dishes"][0]
            assert safe_d["veg_type"] == "veg" and "peanut" not in safe_d["allergens"] and "dairy" not in safe_d["allergens"]

            # Add -> preview -> modify cart -> verify confirmation invalidated
            await s1.call_tool("add_to_cart", {"dish_id": safe_d["dish_id"], "quantity": 1})
            prev_stale = _parse_mcp(await s1.call_tool("preview_order", {}))
            await s1.call_tool("add_to_cart", {"dish_id": safe_d["dish_id"], "quantity": 2, "mode": "set_quantity"})
            bad_stale = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_stale["confirmation_id"]}))
            assert bad_stale.get("error") is True and bad_stale["code"] in ("CONFIRMATION_INVALIDATED", "CART_MODIFIED_AFTER_PREVIEW")
            print("PASS: Cart modification invalidates prior confirmation_id over MCP")

            # Preview -> expire -> verify rejected
            prev_exp = _parse_mcp(await s1.call_tool("preview_order", {}))
            db = SessionLocal()
            try:
                conf = db.get(OrderConfirmation, prev_exp["confirmation_id"])
                conf.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
                db.commit()
            finally:
                db.close()
            bad_exp = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_exp["confirmation_id"]}))
            assert bad_exp.get("error") is True and bad_exp["code"] == "CONFIRMATION_EXPIRED"
            print("PASS: Expired confirmation_id rejected over MCP")

            # Preview -> place with idempotency_key -> duplicate returns SAME order
            prev_ok = _parse_mcp(await s1.call_tool("preview_order", {}))
            ord1 = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_ok["confirmation_id"], "idempotency_key": "audit-dup-1"}))
            ord2 = _parse_mcp(await s1.call_tool("place_order", {"confirmation_id": prev_ok["confirmation_id"], "idempotency_key": "audit-dup-1"}))
            assert ord1["order_id"] == ord2["order_id"] and ord2["deduplicated"] is True
            print("PASS: Duplicate order prevented cleanly via idempotency_key over MCP")

            # User 2 (isolated Jain user in Pune) cannot track/cancel User 1's order
            async with streamablehttp_client(f"{BASE_URL}/mcp", headers={"Authorization": f"Bearer {t2}"}) as (r2, w2, _):
                async with ClientSession(r2, w2) as s2:
                    await s2.initialize()
                    t_deny = _parse_mcp(await s2.call_tool("track_order", {"order_id": ord1["order_id"]}))
                    c_deny = _parse_mcp(await s2.call_tool("cancel_order", {"order_id": ord1["order_id"]}))
                    assert t_deny.get("error") is True and t_deny["code"] == "ORDER_ACCESS_DENIED"
                    assert c_deny.get("error") is True and c_deny["code"] == "ORDER_ACCESS_DENIED"
                    print("PASS: Cross-user track_order & cancel_order denied over MCP")


def main() -> None:
    verify_production_config_guards()
    verify_postgresql_ddl_compilation()

    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)
    assert server.started, "Audit server failed to start"

    try:
        asyncio.run(verify_mcp_and_no_silent_fallback())
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        try:
            os.unlink(_tmp_db.name)
        except OSError:
            pass
    print("\nALL INDEPENDENT AUDIT VERIFICATIONS PASSED!")


if __name__ == "__main__":
    main()
