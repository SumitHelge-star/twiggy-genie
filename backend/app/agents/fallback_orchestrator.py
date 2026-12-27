"""Deterministic MCP-backed fallback orchestrator (English & Hinglish).

Used automatically when no external LLM API key (GEMINI/GROQ/OPENROUTER) is configured.
IMPORTANT: It STILL communicates through the REAL remote MCP server (`/mcp`) via Bearer token
and produces real tool traces, real safety enforcement, real confirmation IDs, and honest responses.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any

# Ensure local MCP calls bypass outbound HTTP proxies
os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
os.environ.setdefault("no_proxy", "127.0.0.1,localhost")

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.core.config import settings
from app.core.constants import CUISINES, normalize_allergen, normalize_city


def _extract_budget(text: str) -> int | None:
    patterns = [
        r"(?:under|below|within|max|budget|upto|up to|less than)\s*(?:rs\.?|inr|₹)?\s*(\d{2,5})",
        r"(?:rs\.?|inr|₹)\s*(\d{2,5})\s*(?:ke andar|under|max)?",
        r"(\d{2,5})\s*(?:ke andar|ka|mein|me|rupees|rs|inr|budget)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            val = int(m.group(1))
            if 50 <= val <= 50000:
                return val
    return None


def _extract_eta(text: str) -> int | None:
    m = re.search(r"(?:in|within|under|fast|less than)\s*(\d{1,3})\s*(?:min|mins|minutes)", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return None


def _extract_quantity(text: str) -> int | None:
    word_map = {
        "one": 1, "ek": 1, "single": 1,
        "two": 2, "do": 2, "double": 2, "couple": 2,
        "three": 3, "teen": 3,
        "four": 4, "char": 4, "chaar": 4,
        "five": 5, "paanch": 5, "panch": 5,
        "ten": 10, "das": 10,
    }
    m_digit = re.search(r"\b(\d{1,2})\s*(?:x|plates?|bowls?|items?|pcs?|biryanis?|dosas?|paneer|orders?)?\b", text, re.IGNORECASE)
    if m_digit:
        n = int(m_digit.group(1))
        if n <= 30 and not re.search(r"(?:under|below|₹|rs|min|budget|andar|above)\s*" + re.escape(m_digit.group(1)), text, re.IGNORECASE):
            # Avoid picking budget/ETA numbers as quantity
            if n <= 20:
                return n
    for word, val in word_map.items():
        if re.search(rf"\b{word}\b", text, re.IGNORECASE):
            return val
    return None


def _extract_city(text: str) -> str | None:
    for candidate in ("bengaluru", "bangalore", "mumbai", "delhi", "hyderabad", "pune", "chennai"):
        if re.search(rf"\b{candidate}\b", text, re.IGNORECASE):
            return normalize_city(candidate)
    return None


def _extract_cuisine(text: str) -> str | None:
    t = text.lower()
    for c in CUISINES:
        if c.lower() in t:
            return c
    if "dessert" in t or "sweet" in t or "mithai" in t:
        return "Desserts"
    if "seafood" in t or "fish" in t or "prawn" in t or "shrimp" in t:
        return "Seafood"
    if "healthy" in t or "salad" in t or "light" in t:
        return "Healthy"
    if "chaat" in t or "street" in t:
        return "Street Food"
    return None


def _extract_extra_allergens(text: str) -> list[str]:
    t = text.lower()
    found: list[str] = []
    for kw in ("peanut", "peanuts", "dairy", "milk", "gluten", "soy", "soya", "egg", "eggs", "shellfish", "prawn", "prawns", "tree nut", "nuts", "cashew", "almond"):
        if re.search(rf"(?:no|without|allergic to|avoid|free|nahi)\s+(?:any\s+)?{kw}", t) or re.search(rf"{kw}\s*free", t):
            found.append(normalize_allergen(kw))
    return sorted(set(found))


def _is_hinglish(text: str) -> bool:
    hints = ("mujhe", "chahiye", "andar", "khana", "kar do", "kardo", "nahi", "isme", "toh", "kya", "mera", "meri", "kahan", "dikhao", "btao", "batao")
    t = text.lower()
    return any(h in t for h in hints)


def _extract_dish_keyword(text: str) -> str | None:
    dishes = [
        "prawn curry", "egg fried rice", "chicken biryani", "paneer biryani",
        "mutton biryani", "veg dum biryani", "biryani", "mysore masala dosa",
        "masala dosa", "dosa", "idli", "medu vada", "vada pav", "pav bhaji",
        "pani puri", "bhel puri", "sprouts chaat", "quinoa salad", "paneer tikka salad",
        "paneer butter masala", "kadai paneer", "butter chicken", "chettinad chicken",
        "chicken kathi roll", "kung pao chicken", "dal makhani", "dal tadka",
        "chole", "aloo paratha", "millet khichdi", "jeera rice", "lemon rice",
        "schezwan fried rice", "hakka noodles", "veg manchurian", "gulab jamun",
        "rasmalai", "peanut chikki", "rogan josh", "veg thali", "paneer", "dessert",
    ]
    t = text.lower()
    for d in dishes:
        if d in t:
            return d
    return None


def _parse_tool_json(result: Any) -> dict[str, Any]:
    if hasattr(result, "structuredContent") and isinstance(result.structuredContent, dict):
        # FastMCP wraps dict returns directly or under "result"
        if "result" in result.structuredContent and isinstance(result.structuredContent["result"], dict):
            return result.structuredContent["result"]
        return result.structuredContent
    if hasattr(result, "content") and result.content:
        text = getattr(result.content[0], "text", "")
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return {"raw": text}
    return {}


async def _call_mcp_tool(
    session: ClientSession,
    name: str,
    args: dict[str, Any],
    traces: list[dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    try:
        res = await session.call_tool(name, args)
        data = _parse_tool_json(res)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        status = "error" if data.get("error") else "ok"
        traces.append(
            {
                "tool": name,
                "status": status,
                "duration_ms": elapsed_ms,
                "input": args,
                "output_summary": _summarize_output(name, data),
            }
        )
        return data
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        traces.append(
            {
                "tool": name,
                "status": "error",
                "duration_ms": elapsed_ms,
                "input": args,
                "output_summary": str(exc)[:180],
            }
        )
        return {"error": True, "code": "MCP_CALL_FAILED", "message": str(exc)}


def _summarize_output(name: str, data: dict[str, Any]) -> str:
    if data.get("error"):
        return f"{data.get('code', 'ERROR')}: {str(data.get('message', ''))[:120]}"
    if name == "search_restaurants":
        return f"Found {data.get('total', 0)} restaurants in {data.get('city', '')}"
    if name == "get_menu":
        r = data.get("restaurant", {})
        return f"{r.get('name', '')}: {data.get('dish_count', 0)} matching dishes"
    if name in ("add_to_cart", "view_cart"):
        return f"{data.get('item_count', 0)} item(s), total ₹{data.get('total', 0)}"
    if name == "preview_order":
        return f"Preview ready: {data.get('confirmation_id', '')}, ₹{data.get('total', 0)}"
    if name == "place_order":
        return f"Order {data.get('order_id', '')} ({data.get('status', '')})"
    if name in ("track_order", "cancel_order"):
        return f"Order {data.get('order_id', '')}: {data.get('status', '')}"
    return "OK"


async def run_deterministic_mcp_turn(
    *,
    message: str,
    bearer_token: str,
    user_profile: dict[str, Any],
    memory_summary: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any]:
    """Execute a conversational turn against the real MCP server without requiring an LLM key."""
    text = message.strip()
    low = text.lower()
    hinglish = _is_hinglish(text)
    traces: list[dict[str, Any]] = []
    dish_cards: list[dict[str, Any]] = []
    order_preview: dict[str, Any] | None = None
    order_result: dict[str, Any] | None = None
    new_context = dict(context or {})

    headers = {"Authorization": f"Bearer {bearer_token}"}
    async with streamablehttp_client(settings.MCP_SERVER_URL, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 1) Explicit confirmation of pending order
            pending_conf = new_context.get("pending_confirmation")
            is_yes = bool(re.search(r"^\s*(yes|yep|yeah|confirm|confirmed|place order|place it|go ahead|haan|ha|ok confirm|approve|do it|double confirm)\b", low))
            is_no = bool(re.search(r"^\s*(no|cancel preview|nahi|stop|wait|don't|dont)\b", low))

            if pending_conf and is_yes:
                needs_hv = bool(pending_conf.get("requires_high_value_confirm"))
                hv_step = int(pending_conf.get("high_value_step", 0))
                if needs_hv and hv_step < 1:
                    new_context["pending_confirmation"] = {**pending_conf, "high_value_step": 1}
                    reply = (
                        f"⚠️ This order totals **₹{pending_conf['total']}**, which is above ₹2,000. "
                        f"For your safety, please **confirm one more time** that you want to place this order."
                    )
                    return _pack_response(reply, traces, dish_cards, pending_conf, None, new_context, needs_clarification=True)

                res = await _call_mcp_tool(
                    session,
                    "place_order",
                    {
                        "confirmation_id": pending_conf["confirmation_id"],
                        "high_value_confirmed": needs_hv,
                    },
                    traces,
                )
                if res.get("error"):
                    reply = f"Couldn't place the order: {res.get('message')}"
                    new_context.pop("pending_confirmation", None)
                else:
                    order_result = res
                    new_context.pop("pending_confirmation", None)
                    reply = (
                        f"Order confirmed! **{res['order_id']}** from **{res['restaurant_name']}** "
                        f"for **₹{res['total']}** is now `{res['status']}` and should arrive in ~{res['eta_minutes']} min."
                    )
                return _pack_response(reply, traces, dish_cards, None, order_result, new_context)

            if pending_conf and is_no:
                new_context.pop("pending_confirmation", None)
                reply = "No problem! I didn't place the order. Want to change anything in your cart?"
                return _pack_response(reply, traces, dish_cards, None, None, new_context)

            # 2) Cancel order
            if any(k in low for k in ("cancel order", "cancel my order", "cancel last", "order cancel")):
                res = await _call_mcp_tool(session, "cancel_order", {"reason": "User requested via chat"}, traces)
                if res.get("error"):
                    reply = f"Couldn't cancel your order: {res.get('message')}"
                else:
                    order_result = res
                    reply = (
                        f"Aapka order **{res['order_id']}** cancel kar diya gaya hai."
                        if hinglish
                        else f"Done — order **{res['order_id']}** has been cancelled (`{res['status']}`)."
                    )
                return _pack_response(reply, traces, dish_cards, None, order_result, new_context)

            # 3) Track order
            if any(k in low for k in ("where is my order", "track order", "track my order", "order status", "mera order kahan")):
                res = await _call_mcp_tool(session, "track_order", {}, traces)
                if res.get("error"):
                    reply = res.get("message", "No active orders found.")
                else:
                    order_result = res
                    reply = (
                        f"Order **{res['order_id']}** from **{res['restaurant_name']}** is currently **{res['status']}** "
                        f"(total ₹{res['total']}, ETA ~{res['eta_minutes']} min)."
                    )
                return _pack_response(reply, traces, dish_cards, None, order_result, new_context)

            # 4) Ambiguous single-line requests ("something nice", "surprise me"?)
            if low in ("something nice", "food", "anything", "help", "kuch accha", "kuch acha", "hi", "hello", "hey"):
                reply = (
                    "What are you in the mood for today? Tell me a cuisine or dish, spice level, and budget "
                    "(for example: *\"Spicy vegetarian dinner under ₹300 in 30 minutes\"*)."
                )
                return _pack_response(reply, traces, dish_cards, None, None, new_context, needs_clarification=True)

            # 5) Check allergen question ("isme peanuts toh nahi hai?")
            if ("peanut" in low or "allergen" in low or "allergy" in low) and any(w in low for w in ("isme", "contain", "have", "safe", "check", "toh nahi")):
                cart = await _call_mcp_tool(session, "view_cart", {}, traces)
                items = cart.get("items", [])
                if not items:
                    last_dishes = new_context.get("last_dishes", [])
                    if last_dishes:
                        summary = "; ".join(
                            f"{d['name']}: allergens={', '.join(d.get('allergens') or []) or 'none'}"
                            for d in last_dishes[:3]
                        )
                        reply = f"Here's the allergen check for the dishes I just showed: {summary}."
                    else:
                        reply = "Your cart is currently empty. Tell me which dish you'd like to check for allergens!"
                    return _pack_response(reply, traces, dish_cards, None, None, new_context)
                summary = "; ".join(
                    f"{i['name']}: {', '.join(i.get('allergens') or []) or 'allergen-free'}"
                    for i in items
                )
                reply = f"Allergen check for your cart — {summary}. Diet compatible: **{cart.get('diet_compatible')}**."
                return _pack_response(reply, traces, dish_cards, None, None, new_context)

            # 6) View cart / checkout preview
            if any(k in low for k in ("preview order", "checkout", "place order", "confirm order", "order preview", "show bill")):
                budget = _extract_budget(text)
                args: dict[str, Any] = {}
                if budget:
                    args["hard_budget"] = budget
                res = await _call_mcp_tool(session, "preview_order", args, traces)
                if res.get("error"):
                    reply = f"Can't preview order yet: {res.get('message')}"
                    dish_cards = res.get("alternatives", [])[:4]
                else:
                    order_preview = res
                    new_context["pending_confirmation"] = res
                    hv_note = (
                        "\n\n⚠️ **High-value order (>₹2,000):** Please reply **Confirm** twice to proceed."
                        if res.get("requires_high_value_confirm")
                        else ""
                    )
                    reply = (
                        f"Here's your order preview from **{res['restaurant']['name']}**: "
                        f"Total **₹{res['total']}** (ETA ~{res['eta_minutes']} min). "
                        f"Confirmation ID: `{res['confirmation_id']}`.{hv_note}\n\n"
                        "Should I place this order?"
                    )
                return _pack_response(reply, traces, dish_cards, order_preview, None, new_context)

            # 7) "Remove the second item" / "remove ..."
            if "remove" in low or "hata" in low:
                cart = await _call_mcp_tool(session, "view_cart", {}, traces)
                items = cart.get("items", [])
                if not items:
                    reply = "Your cart is already empty!"
                    return _pack_response(reply, traces, dish_cards, None, None, new_context)
                idx = 1 if ("second" in low or "2nd" in low or "doosra" in low) else 0
                if idx >= len(items):
                    idx = 0
                target = items[idx]
                res = await _call_mcp_tool(
                    session, "add_to_cart", {"dish_id": target["dish_id"], "quantity": 0, "mode": "set_quantity"}, traces
                )
                reply = f"Removed **{target['name']}** from your cart. Remaining total: **₹{res.get('total', 0)}**."
                return _pack_response(reply, traces, dish_cards, None, None, new_context)

            # 8) "Make it two" / "quantity do kar do"
            if any(k in low for k in ("make it", "quantity", "kar do", "kardo")):
                qty = _extract_quantity(text) or 2
                cart = await _call_mcp_tool(session, "view_cart", {}, traces)
                items = cart.get("items", [])
                if items:
                    target = items[-1]
                    res = await _call_mcp_tool(
                        session,
                        "add_to_cart",
                        {"dish_id": target["dish_id"], "quantity": qty, "mode": "set_quantity"},
                        traces,
                    )
                    if res.get("error"):
                        reply = f"Could not update quantity: {res.get('message')}"
                    else:
                        new_context.pop("pending_confirmation", None)
                        reply = (
                            f"Updated **{target['name']}** quantity to **{qty}**. "
                            f"New cart total: **₹{res.get('total', 0)}**."
                        )
                    return _pack_response(reply, traces, dish_cards, None, None, new_context)
                last_dishes = new_context.get("last_dishes", [])
                if last_dishes:
                    d = last_dishes[0]
                    res = await _call_mcp_tool(session, "add_to_cart", {"dish_id": d["dish_id"], "quantity": qty}, traces)
                    if res.get("error"):
                        reply = f"Couldn't add {d['name']}: {res.get('message')}"
                    else:
                        reply = f"Added **{qty}× {d['name']}** to your cart! Total: **₹{res.get('total', 0)}**."
                    return _pack_response(reply, traces, dish_cards, None, None, new_context)
                reply = "Which dish would you like me to make two of? Your cart is empty right now."
                return _pack_response(reply, traces, dish_cards, None, None, new_context, needs_clarification=True)

            # 9) "Order my usual"
            if "usual" in low or "repeat" in low or "last time" in low:
                usual = (memory_summary or {}).get("usual_dish")
                if not usual:
                    reply = "You don't have a usual order yet — tell me what you're craving and I'll remember it for next time!"
                    return _pack_response(reply, traces, dish_cards, None, None, new_context, needs_clarification=True)
                res = await _call_mcp_tool(session, "add_to_cart", {"dish_id": usual["dish_id"], "quantity": 1}, traces)
                if res.get("error"):
                    reply = f"Couldn't add your usual ({usual['name']}): {res.get('message')}"
                    dish_cards = res.get("alternatives", [])[:4]
                    return _pack_response(reply, traces, dish_cards, None, None, new_context)
                prev = await _call_mcp_tool(session, "preview_order", {}, traces)
                if not prev.get("error"):
                    order_preview = prev
                    new_context["pending_confirmation"] = prev
                    reply = (
                        f"Added your usual **{usual['name']}** from **{usual['restaurant_name']}**! "
                        f"Total: **₹{prev['total']}** (ETA ~{prev['eta_minutes']} min). Confirm to place?"
                    )
                else:
                    reply = f"Added your usual **{usual['name']}** to your cart."
                return _pack_response(reply, traces, dish_cards, order_preview, None, new_context)

            # 10) General restaurant / dish discovery + smart ordering
            budget = _extract_budget(text)
            max_eta = _extract_eta(text)
            city = _extract_city(text)
            cuisine = _extract_cuisine(text)
            dish_kw = _extract_dish_keyword(text)
            extra_allergens = _extract_extra_allergens(text)
            is_spicy = any(k in low for k in ("spicy", "tikha", "teekha", "hot", "mirchi"))
            is_mild = any(k in low for k in ("less spicy", "mild", "light", "sweet", "no spice"))
            is_jain = "jain" in low
            diet_override = "jain" if is_jain else ("veg" if re.search(r"\b(veg|vegetarian)\b", low) and "non" not in low else None)
            want_faster = any(k in low for k in ("faster", "quick", "fast", "jaldi"))
            sort_by = "eta" if (want_faster or max_eta) else "rating"

            # Check if user explicitly mentions a restaurant name or ID (e.g. R007, Spice House 7)
            rest_id_match = re.search(r"\b(R\d{3})\b", text, re.IGNORECASE)
            if rest_id_match:
                rid = rest_id_match.group(1).upper()
                menu_res = await _call_mcp_tool(session, "get_menu", {"restaurant_id": rid, "safe_only": True}, traces)
                if not menu_res.get("error"):
                    dishes = menu_res.get("dishes", [])[:6]
                    dish_cards = dishes
                    new_context["last_dishes"] = dishes
                    r = menu_res["restaurant"]
                    if not dishes:
                        reply = f"No safe dishes matched your profile at **{r['name']}** ({r['id']})."
                    else:
                        reply = (
                            f"Here are safe options from **{r['name']}** ({r['cuisine']}, ETA ~{r['eta_minutes']} min). "
                            "Tap **Add to cart** on any dish below!"
                        )
                    return _pack_response(reply, traces, dish_cards, None, None, new_context)

            search_args: dict[str, Any] = {
                "city": city or user_profile.get("city"),
                "open_only": True,
                "sort_by": sort_by,
                "limit": 8,
            }
            if dish_kw and dish_kw != "dessert":
                search_args["query"] = dish_kw
            elif cuisine:
                search_args["cuisine"] = cuisine
            if diet_override:
                search_args["diet"] = diet_override
            if is_jain:
                search_args["jain_only"] = True
            if extra_allergens:
                search_args["exclude_allergens"] = extra_allergens
            if budget:
                search_args["max_price"] = budget
            if is_spicy:
                search_args["min_spice"] = 3
            elif is_mild:
                search_args["max_spice"] = 2
            if max_eta:
                search_args["max_eta_minutes"] = max_eta

            search_res = await _call_mcp_tool(session, "search_restaurants", search_args, traces)
            restaurants = search_res.get("restaurants", [])

            # Collect matching dishes across top restaurants
            collected: list[dict[str, Any]] = []
            for r in restaurants:
                for sd in r.get("sample_dishes", []):
                    collected.append(sd)

            # Explicit allergen refusal messaging (e.g., prawn curry for shellfish allergy, egg fried rice for egg allergy)
            user_allergens = set(user_profile.get("allergens") or [])
            requested_conflict = None
            if dish_kw:
                if "prawn" in dish_kw and "shellfish" in user_allergens:
                    requested_conflict = ("shellfish", dish_kw)
                elif "egg" in dish_kw and "egg" in user_allergens:
                    requested_conflict = ("egg", dish_kw)
                elif "peanut" in dish_kw and "peanut" in user_allergens:
                    requested_conflict = ("peanut", dish_kw)

            exact_matches_found = bool(collected)
            if requested_conflict or (not collected and dish_kw != "dessert"):
                # Try broader safe search for alternatives
                alt_args = {
                    "city": city or user_profile.get("city"),
                    "open_only": True,
                    "sort_by": "rating",
                    "limit": 6,
                }
                if budget:
                    alt_args["max_price"] = budget
                if is_jain:
                    alt_args["jain_only"] = True
                if extra_allergens:
                    alt_args["exclude_allergens"] = extra_allergens
                alt_res = await _call_mcp_tool(session, "search_restaurants", alt_args, traces)
                for r in alt_res.get("restaurants", []):
                    for sd in r.get("sample_dishes", []):
                        collected.append(sd)

            # Deduplicate by dish_id
            seen_ids: set[str] = set()
            unique_dishes: list[dict[str, Any]] = []
            for d in collected:
                did = d.get("dish_id") or d.get("id")
                if did and did not in seen_ids:
                    seen_ids.add(did)
                    unique_dishes.append(d)

            dish_cards = unique_dishes[:6]
            new_context["last_dishes"] = dish_cards

            # Handle high-quantity office order ONLY when the requested dish actually matched!
            qty_req = _extract_quantity(text)
            if (
                ("order" in low or "buy" in low)
                and qty_req
                and qty_req >= 2
                and dish_cards
                and exact_matches_found
                and not requested_conflict
            ):
                chosen = dish_cards[0]
                if qty_req * chosen["price"] > settings.HIGH_VALUE_THRESHOLD or ("biryani" in low and qty_req >= 2):
                    add_res = await _call_mcp_tool(
                        session,
                        "add_to_cart",
                        {"dish_id": chosen["dish_id"], "quantity": qty_req, "replace_restaurant": True},
                        traces,
                    )
                    if not add_res.get("error"):
                        prev = await _call_mcp_tool(
                            session,
                            "preview_order",
                            {"hard_budget": budget} if budget else {},
                            traces,
                        )
                        if not prev.get("error"):
                            order_preview = prev
                            new_context["pending_confirmation"] = prev
                            hv_msg = (
                                f"\n\n⚠️ Since this total (**₹{prev['total']}**) is above ₹2,000, I'll ask you to **confirm twice** before placing the order."
                                if prev.get("requires_high_value_confirm")
                                else ""
                            )
                            reply = (
                                f"I added **{qty_req}× {chosen['name']}** from **{chosen['restaurant_name']}** "
                                f"to your cart. Total with fees: **₹{prev['total']}** (ETA ~{prev['eta_minutes']} min).{hv_msg}\n\n"
                                "Would you like me to proceed?"
                            )
                            return _pack_response(reply, traces, dish_cards[:3], order_preview, None, new_context)

            if requested_conflict:
                alg, req_dish = requested_conflict
                reply = (
                    f"I can't add **{req_dish}** because your profile lists a **{alg} allergy**. "
                    "Safety first! Here are safe, highly rated alternatives you can enjoy instead:"
                )
            elif not dish_cards:
                missing_what = dish_kw or cuisine or "those filters"
                reply = (
                    f"I couldn't find any safe **{missing_what}** options in **{search_args['city']}** "
                    "with your active constraints. Try switching cities, raising the budget, or widening the ETA!"
                )
            elif dish_kw and not exact_matches_found:
                reply = (
                    f"I couldn't find **{dish_kw}** at open restaurants in **{search_args['city']}**, "
                    f"so I didn't add a substitute to your cart. Here are safe `{user_profile.get('diet')}` alternatives instead:"
                )
            elif hinglish:
                reply = (
                    f"Yeh rahe aapke liye safe aur tasty options **{search_args['city']}** mein "
                    f"(diet: `{user_profile.get('diet')}`, allergens excluded: `{', '.join(user_profile.get('allergens') or []) or 'none'}`):"
                )
            else:
                notes = []
                if budget:
                    notes.append(f"under ₹{budget}")
                if max_eta:
                    notes.append(f"within {max_eta} min")
                if is_spicy:
                    notes.append("spicy")
                if is_jain:
                    notes.append("Jain-friendly")
                desc = f" ({', '.join(notes)})" if notes else ""
                reply = (
                    f"I found **{len(dish_cards)} safe picks** in **{search_args['city']}**{desc} matching your "
                    f"`{user_profile.get('diet')}` profile"
                    + (f" (no {', '.join(user_profile.get('allergens') or [])})" if user_profile.get("allergens") else "")
                    + ". Tap **Add to cart** on any dish, or tell me which one you'd like to preview!"
                )

            return _pack_response(reply, traces, dish_cards, order_preview, order_result, new_context)


def _pack_response(
    reply: str,
    traces: list[dict[str, Any]],
    dish_cards: list[dict[str, Any]],
    order_preview: dict[str, Any] | None,
    order_result: dict[str, Any] | None,
    context: dict[str, Any],
    *,
    needs_clarification: bool = False,
) -> dict[str, Any]:
    return {
        "reply": reply,
        "engine": "deterministic_mcp_fallback",
        "tool_traces": traces,
        "dish_cards": dish_cards,
        "order_preview": order_preview,
        "order_result": order_result,
        "needs_clarification": needs_clarification,
        "context": context,
    }
