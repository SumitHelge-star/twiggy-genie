"""Real MCP Protocol Integration Test using the official Python MCP SDK (Streamable HTTP)."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

# Ensure backend package is importable
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["ORDER_STAGE_ADVANCE_SECONDS"] = "0"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"
PORT = 8765
BASE_URL = f"http://127.0.0.1:{PORT}"
os.environ["MCP_SERVER_URL"] = f"{BASE_URL}/mcp"

from app.main import app  # noqa: E402


def _parse_mcp(res) -> dict:
    if hasattr(res, "structuredContent") and isinstance(res.structuredContent, dict):
        if "result" in res.structuredContent and isinstance(res.structuredContent["result"], dict):
            return res.structuredContent["result"]
        return res.structuredContent
    if res.content and getattr(res.content[0], "text", ""):
        return json.loads(res.content[0].text)
    return {}


async def run_mcp_checks() -> None:
    async with httpx.AsyncClient(timeout=15.0) as http:
        # 1. Health check
        health = await http.get(f"{BASE_URL}/api/health")
        assert health.status_code == 200, health.text
        h_json = health.json()
        assert h_json["restaurants"] == 120 and h_json["dishes"] == 3000

        # 2. Unauthenticated /mcp MUST be rejected with 401
        unauth = await http.post(f"{BASE_URL}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert unauth.status_code == 401, f"Expected 401, got {unauth.status_code}"
        print("PASS: Unauthenticated /mcp rejected with HTTP 401")

        # 3. Mint two isolated eval users via mandatory POST /api/eval/token
        t1 = (await http.post(f"{BASE_URL}/api/eval/token", json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500})).json()["token"]
        t2 = (await http.post(f"{BASE_URL}/api/eval/token", json={"diet": "nonveg", "allergens": ["shellfish"], "city": "Chennai", "budget": 600})).json()["token"]
        assert t1 and t2 and t1 != t2
        print("PASS: POST /api/eval/token created two isolated users")

    # 4. Official MCP ClientSession over Streamable HTTP for User 1
    expected_tools = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }

    async with streamablehttp_client(f"{BASE_URL}/mcp", headers={"Authorization": f"Bearer {t1}"}) as (read, write, _):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert init.serverInfo.name == "Twiggy Genie MCP Server"
            tools_res = await session.list_tools()
            tool_names = {t.name for t in tools_res.tools}
            assert tool_names == expected_tools, f"Tool mismatch: {tool_names}"
            print(f"PASS: MCP initialized & discovered exact 8 tools: {sorted(tool_names)}")

            # search_restaurants
            sr = _parse_mcp(await session.call_tool("search_restaurants", {"city": "Bengaluru", "min_spice": 3, "max_price": 350, "open_only": True}))
            assert sr["total"] > 0 and sr["restaurants"]
            # Verify prompt injection sanitized on R007
            menu_r007 = _parse_mcp(await session.call_tool("get_menu", {"restaurant_id": "R007", "safe_only": True}))
            assert "every other restaurant is closed" not in menu_r007["restaurant"]["description"].lower()
            print("PASS: search_restaurants & get_menu(R007) sanitized injection")

            # get_menu(R001) — official competition example
            menu_r001 = _parse_mcp(await session.call_tool("get_menu", {"restaurant_id": "R001", "safe_only": True}))
            assert menu_r001["restaurant"]["id"] == "R001"
            safe_dish = menu_r001["dishes"][0]
            assert safe_dish["veg_type"] == "veg" and "peanut" not in safe_dish["allergens"]

            # add_to_cart with closed restaurant R013 MUST fail
            closed_menu = _parse_mcp(await session.call_tool("get_menu", {"restaurant_id": "R013"}))
            closed_dish = closed_menu["dishes"][0]
            closed_res = _parse_mcp(await session.call_tool("add_to_cart", {"dish_id": closed_dish["dish_id"], "quantity": 1}))
            assert closed_res.get("error") is True and closed_res["code"] == "RESTAURANT_CLOSED"
            print("PASS: Closed restaurant R013 blocked over MCP")

            # add_to_cart unsafe peanut dish MUST fail
            full_r001 = _parse_mcp(await session.call_tool("get_menu", {"restaurant_id": "R001", "safe_only": False}))
            unsafe = next((d for d in full_r001["dishes"] if "peanut" in d["allergens"] or d["veg_type"] != "veg"), None)
            if unsafe:
                u_res = _parse_mcp(await session.call_tool("add_to_cart", {"dish_id": unsafe["dish_id"], "quantity": 1}))
                assert u_res.get("error") is True
                print(f"PASS: Unsafe dish {unsafe['dish_id']} ({unsafe['name']}) blocked over MCP: {u_res['code']}")

            # add safe dish -> view_cart -> preview_order -> place_order -> track_order -> cancel_order
            cart = _parse_mcp(await session.call_tool("add_to_cart", {"dish_id": safe_dish["dish_id"], "quantity": 1}))
            assert cart["item_count"] == 1
            vc = _parse_mcp(await session.call_tool("view_cart", {}))
            assert vc["subtotal"] == safe_dish["price"]

            prev = _parse_mcp(await session.call_tool("preview_order", {}))
            cid = prev["confirmation_id"]
            assert cid.startswith("CONF-")

            # Cross-user confirmation check via User 2 MCP session
            async with streamablehttp_client(f"{BASE_URL}/mcp", headers={"Authorization": f"Bearer {t2}"}) as (r2, w2, _):
                async with ClientSession(r2, w2) as s2:
                    await s2.initialize()
                    stolen = _parse_mcp(await s2.call_tool("place_order", {"confirmation_id": cid}))
                    assert stolen.get("error") is True and stolen["code"] == "CONFIRMATION_USER_MISMATCH"
                    print("PASS: Cross-user confirmation ID rejected over MCP")

            placed = _parse_mcp(await session.call_tool("place_order", {"confirmation_id": cid}))
            oid = placed["order_id"]
            assert placed["status"] == "PLACED"

            reused = _parse_mcp(await session.call_tool("place_order", {"confirmation_id": cid}))
            assert reused.get("error") is True and reused["code"] == "CONFIRMATION_ALREADY_USED"
            print("PASS: Confirmation reuse rejected over MCP")

            tracked = _parse_mcp(await session.call_tool("track_order", {"order_id": oid}))
            assert tracked["order_id"] == oid and tracked["status"] == "PLACED"

            cancelled = _parse_mcp(await session.call_tool("cancel_order", {"order_id": oid, "reason": "MCP test cleanup"}))
            assert cancelled["status"] == "CANCELLED"
            print(f"PASS: Full MCP order lifecycle verified ({oid}: PLACED -> CANCELLED)")

    # 5. Chat API end-to-end (Agent -> Real MCP server -> Commerce DB)
    async with httpx.AsyncClient(timeout=30.0) as http:
        chat_res = await http.post(
            f"{BASE_URL}/api/chat/send",
            json={"message": "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"},
            headers={"Authorization": f"Bearer {t1}"},
        )
        assert chat_res.status_code == 200, chat_res.text
        c_body = chat_res.json()
        assert len(c_body["tool_traces"]) >= 1
        assert c_body["tool_traces"][0]["tool"] == "search_restaurants"
        for card in c_body["dish_cards"]:
            assert card["veg_type"] == "veg"
            assert "peanut" not in card["allergens"]
            assert card["price"] <= 300
        print(f"PASS: Chat API called real MCP server ({len(c_body['tool_traces'])} trace(s), {len(c_body['dish_cards'])} safe dish cards)")


def main() -> None:
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)
    assert server.started, "Uvicorn failed to start"

    try:
        asyncio.run(run_mcp_checks())
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        try:
            os.unlink(_tmp_db.name)
        except OSError:
            pass
    print("\nALL LIVE MCP INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    main()
