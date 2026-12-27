"""LangGraph AI agent connecting to the real remote Twiggy MCP server (`/mcp`).

Guarantees:
- Never silently substitutes deterministic fallback when `allow_fallback=False`.
- Records actual `provider`, `model`, `engine`, `fallback_used`, `token_usage`, and `estimated_cost_usd` per turn.
- Retries across configured LLM providers (Gemini -> Groq -> OpenRouter) before failing/falling back.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import time
from typing import Annotated, Any, TypedDict

# Ensure local MCP calls bypass outbound HTTP proxies
os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
os.environ.setdefault("no_proxy", "127.0.0.1,localhost")

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from app.agents.confirmation_state import (
    STATE_AWAITING_FIRST,
    STATE_AWAITING_SECOND,
    STATE_IDLE,
    compute_turn_confirmation_policy,
)
from app.agents.fallback_orchestrator import run_deterministic_mcp_turn
from app.agents.llm import get_llm_candidates
from app.agents.prompts import build_system_prompt
from app.core.config import estimate_cost_usd, settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

import re

MAX_AGENT_STEPS = 6
MAX_RATE_LIMIT_RETRIES = 1
MUTATING_TOOLS = frozenset({"add_to_cart", "place_order", "cancel_order"})

_ACTION_VERB_RE = re.compile(
    r"\b(order|buy|add|remove|replace|delete|checkout|preview|track|cancel|search|find|get|show|"
    r"mangwa\w*|lao|dikhao|batao|chahiye|kar\s+do|karo)\b",
    re.IGNORECASE,
)
_SPECIFICITY_RE = re.compile(
    r"(\d+|₹|rs\.?|inr|under|below|within|budget|min|mins|minute|minutes|spicy|mild|tikha|"
    r"jain|veg|nonveg|dairy|peanut|soy|egg|gluten|shellfish|nut|biryani|dosa|paneer|chicken|"
    r"noodle|rice|curry|salad|chaat|dessert|thali|roll|paratha|idli|chinese|south\s+indian|"
    r"north\s+indian|street\s+food|seafood|cart|menu|usual|office|last\s+order|my\s+order|restaurant)",
    re.IGNORECASE,
)


def _is_actionable_request(message: str, confirm_policy: dict[str, Any]) -> bool:
    """Return True when the user turn is sufficiently specified to require MCP tool execution.

    Conservative by design: never triggers on ambiguous prompts ('something nice'),
    pure clarifying questions, or cancellations.
    """
    if confirm_policy.get("allow_place_order"):
        return True
    if confirm_policy.get("intent") == "cancel":
        return False
    text = (message or "").strip()
    if not text or "?" in text:
        return False
    return bool(_ACTION_VERB_RE.search(text) and _SPECIFICITY_RE.search(text))


def _format_verified_order_receipt(order_result: dict[str, Any]) -> str:
    """Build a deterministic confirmation message directly from the verified DB order payload."""
    oid = order_result.get("order_id") or order_result.get("id") or "ORDER"
    rest_name = order_result.get("restaurant_name") or "the restaurant"
    total = order_result.get("total")
    status = order_result.get("status") or "PLACED"
    eta = order_result.get("eta_minutes")
    eta_part = f" Estimated delivery time: ~{eta} minutes." if eta else ""
    total_part = f" for **₹{total}**" if total is not None else ""
    return (
        f"Your order has been placed successfully! "
        f"**Order ID:** `{oid}` · **Restaurant:** {rest_name}{total_part} · "
        f"**Status:** `{status}`.{eta_part}"
    )


def _is_transient_rate_limit(exc: Exception) -> bool:
    msg = f"{type(exc).__name__} {exc}".lower()
    return any(
        needle in msg
        for needle in ("429", "rate limit", "ratelimit", "resource_exhausted", "quota", "overloaded", "503")
    )


class _SideEffectOccurredError(RuntimeError):
    """Raised when an LLM fails AFTER a side-effecting MCP tool already succeeded.

    Prevents blindly replaying the turn on a fallback provider and duplicating mutations.
    """

    def __init__(
        self,
        cause: Exception,
        *,
        provider: str,
        model: str,
        tool_traces: list[dict[str, Any]],
        dish_cards: list[dict[str, Any]],
        order_preview: dict[str, Any] | None,
        order_result: dict[str, Any] | None,
        token_usage: dict[str, int],
        context: dict[str, Any],
    ) -> None:
        super().__init__(str(cause))
        self.cause = cause
        self.provider = provider
        self.model = model
        self.tool_traces = tool_traces
        self.dish_cards = dish_cards
        self.order_preview = order_preview
        self.order_result = order_result
        self.token_usage = token_usage
        self.context = context


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    step_count: int


def _parse_mcp_payload(payload: Any) -> dict[str, Any] | None:
    """Decode FastMCP / langchain-mcp-adapters tool outputs into a dict."""
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str):
        try:
            parsed = json.loads(payload)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
    if isinstance(payload, list):
        for block in payload:
            if isinstance(block, dict) and block.get("text"):
                parsed = _parse_mcp_payload(block["text"])
                if parsed is not None:
                    return parsed
            elif isinstance(block, str):
                parsed = _parse_mcp_payload(block)
                if parsed is not None:
                    return parsed
    return None


def _extract_cards_from_tool_payload(
    tool_name: str, payload: Any, dish_cards: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    preview = None
    order_res = None
    data = _parse_mcp_payload(payload)
    if not isinstance(data, dict):
        return None, None

    if tool_name == "search_restaurants":
        for r in data.get("restaurants", [])[:6]:
            for sd in r.get("sample_dishes", [])[:2]:
                if sd.get("safe_for_user") is False:
                    continue
                if len(dish_cards) < 6 and sd not in dish_cards:
                    dish_cards.append(sd)
    elif tool_name == "get_menu":
        for d in data.get("dishes", [])[:25]:
            if d.get("safe_for_user") is False:
                continue
            if len(dish_cards) < 6 and d not in dish_cards:
                dish_cards.append(d)
    elif tool_name == "preview_order" and not data.get("error"):
        preview = data
    elif tool_name in ("place_order", "track_order", "cancel_order") and not data.get("error"):
        order_res = data

    return preview, order_res


def _extract_ai_text(content: Any) -> str:
    """Normalize LangChain AIMessage.content (plain str OR Gemini/OpenAI content blocks list)."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text" and item.get("text"):
                parts.append(str(item["text"]))
        return "\n".join(parts).strip()
    return str(content or "").strip()


def _summarize_trace(tool_name: str, payload: Any) -> str:
    data = _parse_mcp_payload(payload)
    if not isinstance(data, dict):
        return str(payload)[:140]
    if data.get("error"):
        return f"{data.get('code', 'ERROR')}: {str(data.get('message', ''))[:120]}"
    if tool_name == "search_restaurants":
        return f"Found {data.get('total', 0)} restaurants"
    if tool_name == "get_menu":
        return f"{data.get('dish_count', 0)} dishes"
    if tool_name in ("add_to_cart", "view_cart"):
        return f"{data.get('item_count', 0)} item(s), ₹{data.get('total', 0)}"
    if tool_name == "preview_order":
        return f"{data.get('confirmation_id', '')} — ₹{data.get('total', 0)}"
    if tool_name in ("place_order", "track_order", "cancel_order"):
        return f"{data.get('order_id', '')} ({data.get('status', '')})"
    return "OK"


async def _run_langgraph_with_candidate(
    *,
    candidate,
    message: str,
    history: list[dict[str, str]],
    bearer_token: str,
    user_profile: dict[str, Any],
    memory_summary: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any]:
    from langchain_mcp_adapters.client import MultiServerMCPClient

    client = MultiServerMCPClient(
        {
            "twiggy": {
                "transport": "streamable_http",
                "url": settings.MCP_SERVER_URL,
                "headers": {"Authorization": f"Bearer {bearer_token}"},
            }
        }
    )
    tools = await client.get_tools()
    tools_by_name = {t.name: t for t in tools}
    llm_with_tools = candidate.llm.bind_tools(tools)

    tool_traces: list[dict[str, Any]] = []
    dish_cards: list[dict[str, Any]] = []
    order_preview: dict[str, Any] | None = None
    order_result: dict[str, Any] | None = None
    token_usage: dict[str, int] = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    pending_ctx = dict(context.get("pending_confirmation") or {})
    confirm_policy = compute_turn_confirmation_policy(context, message)
    hv_first_seen = (
        context.get("confirmation_state") == STATE_AWAITING_SECOND
        or bool(context.get("hv_first_confirm_seen"))
    )
    cart_mutated_this_turn = False
    hv_blocked_this_turn = False

    async def call_model(state: AgentState) -> dict[str, Any]:
        # On the final allowed step, invoke WITHOUT tools so the model MUST synthesize a final answer
        # instead of emitting a tool call with empty text content.
        model_to_call = candidate.llm if state["step_count"] >= MAX_AGENT_STEPS - 1 else llm_with_tools
        resp = await model_to_call.ainvoke(state["messages"])
        meta = getattr(resp, "usage_metadata", None) or {}
        in_tok = int(meta.get("input_tokens", 0) or 0)
        out_tok = int(meta.get("output_tokens", 0) or 0)
        tot_tok = int(meta.get("total_tokens", in_tok + out_tok) or (in_tok + out_tok))
        token_usage["input_tokens"] += in_tok
        token_usage["output_tokens"] += out_tok
        token_usage["total_tokens"] += tot_tok
        return {"messages": [resp], "step_count": state["step_count"] + 1}

    async def call_tools(state: AgentState) -> dict[str, Any]:
        nonlocal order_preview, order_result, hv_blocked_this_turn, cart_mutated_this_turn
        last = state["messages"][-1]
        tool_messages: list[ToolMessage] = []
        for tc in getattr(last, "tool_calls", []) or []:
            t_name = tc["name"]
            t_args = tc.get("args") or {}
            t_id = tc.get("id", t_name)
            tool = tools_by_name.get(t_name)
            t0 = time.perf_counter()

            # Deterministic confirmation state-machine enforcement:
            # 0) If a DB-verified confirmation is already valid and this turn explicitly authorizes
            #    place_order, block redundant preview_order calls so the model doesn't reset state.
            # 1) Never allow place_order in the same turn that preview_order was generated.
            # 2) Never allow place_order unless confirm_policy explicitly permits it for this turn.
            if (
                t_name == "preview_order"
                and confirm_policy["allow_place_order"]
                and pending_ctx.get("confirmation_id")
                and not cart_mutated_this_turn
            ):
                raw_out = json.dumps(
                    {
                        "error": True,
                        "code": "PREVIEW_ALREADY_ACTIVE",
                        "confirmation_id": pending_ctx["confirmation_id"],
                        "total": pending_ctx.get("total"),
                        "message": (
                            "A valid, up-to-date order preview already exists for this exact cart "
                            f"(confirmation_id={pending_ctx['confirmation_id']}, total=₹{pending_ctx.get('total')}). "
                            "Do NOT regenerate preview_order; call place_order directly."
                        ),
                    }
                )
                status = "error"
            elif t_name == "place_order" and order_preview is not None:
                raw_out = json.dumps(
                    {
                        "error": True,
                        "code": "USER_APPROVAL_REQUIRED_AFTER_PREVIEW",
                        "message": (
                            "A fresh order preview was just generated in this turn. "
                            "STOP here and present the full preview to the user for explicit approval "
                            "before calling place_order."
                        ),
                    }
                )
                status = "error"
            elif t_name == "place_order" and not confirm_policy["allow_place_order"]:
                code = confirm_policy["block_code"] or "EXPLICIT_USER_CONFIRMATION_REQUIRED"
                if code == "HIGH_VALUE_SECOND_CONFIRMATION_NEEDED":
                    hv_blocked_this_turn = True
                    msg = (
                        f"Order total ₹{pending_ctx.get('total')} exceeds ₹2,000. "
                        "This is only the user's FIRST confirmation. DO NOT retry place_order now. "
                        "Ask the user to explicitly confirm ONE MORE TIME before placing."
                    )
                elif code == "CONFIRMATION_CANCELLED_BY_USER":
                    msg = "The user cancelled the pending order confirmation. Do NOT place the order."
                else:
                    msg = (
                        "No explicit order confirmation was received in this turn. "
                        "Do NOT place the order until the user explicitly confirms."
                    )
                raw_out = json.dumps({"error": True, "code": code, "message": msg})
                status = "error"
            elif not tool:
                raw_out = json.dumps({"error": True, "code": "UNKNOWN_TOOL", "message": f"Unknown tool {t_name}"})
                status = "error"
            else:
                try:
                    # Enforce authoritative confirmation_id & high_value_confirmed when state machine permits
                    invoke_args = dict(t_args)
                    if t_name == "place_order" and confirm_policy["allow_place_order"] and pending_ctx.get("confirmation_id"):
                        invoke_args["confirmation_id"] = pending_ctx["confirmation_id"]
                        if confirm_policy["require_high_value_flag"]:
                            invoke_args["high_value_confirmed"] = True
                    out = await tool.ainvoke(invoke_args)
                    parsed_out = _parse_mcp_payload(out)
                    raw_out = json.dumps(parsed_out) if parsed_out is not None else (out if isinstance(out, str) else json.dumps(out))
                    status = "error" if (isinstance(parsed_out, dict) and parsed_out.get("error")) else "ok"
                    if t_name == "add_to_cart" and status == "ok":
                        cart_mutated_this_turn = True
                    pv, ord_r = _extract_cards_from_tool_payload(t_name, parsed_out or out, dish_cards)
                    if pv:
                        order_preview = pv
                    if ord_r:
                        order_result = ord_r
                except Exception as exc:
                    raw_out = json.dumps({"error": True, "code": "TOOL_ERROR", "message": str(exc)})
                    status = "error"

            elapsed = int((time.perf_counter() - t0) * 1000)
            tool_traces.append(
                {
                    "tool": t_name,
                    "status": status,
                    "duration_ms": elapsed,
                    "input": t_args,
                    "output_summary": _summarize_trace(t_name, raw_out),
                }
            )
            tool_messages.append(ToolMessage(content=raw_out, tool_call_id=t_id, name=t_name))
        return {"messages": tool_messages}

    def should_continue(state: AgentState) -> str:
        if state["step_count"] >= MAX_AGENT_STEPS:
            return END
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and getattr(last, "tool_calls", None):
            return "tools"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", call_tools)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    app = graph.compile()

    sys_prompt = build_system_prompt(
        user_profile,
        memory_summary,
        pending_confirmation=pending_ctx or None,
        hv_first_confirm_seen=hv_first_seen,
    )
    lc_messages: list[BaseMessage] = [SystemMessage(content=sys_prompt)]
    for h in history[-12:]:
        if h["role"] == "user":
            lc_messages.append(HumanMessage(content=h["content"]))
        elif h["role"] == "assistant":
            lc_messages.append(AIMessage(content=h["content"]))
    lc_messages.append(HumanMessage(content=message))

    def _finalize_context(base_ctx: dict[str, Any]) -> dict[str, Any]:
        ctx_out = dict(base_ctx or {})
        if dish_cards:
            ctx_out["last_dishes"] = dish_cards
        if order_result and order_result.get("status") == "PLACED":
            ctx_out.pop("pending_confirmation", None)
            ctx_out["confirmation_state"] = STATE_IDLE
            ctx_out["hv_first_confirm_seen"] = False
        elif order_preview:
            ctx_out["pending_confirmation"] = order_preview
            ctx_out["confirmation_state"] = STATE_AWAITING_FIRST
            ctx_out["hv_first_confirm_seen"] = False
        elif cart_mutated_this_turn or confirm_policy["cancel_pending"]:
            ctx_out.pop("pending_confirmation", None)
            ctx_out["confirmation_state"] = STATE_IDLE
            ctx_out["hv_first_confirm_seen"] = False
        elif confirm_policy["next_state_on_no_order"] == STATE_AWAITING_SECOND or hv_blocked_this_turn:
            # Deterministic transition: EVEN IF the LLM did NOT call place_order on Turn 2,
            # the state machine advances AWAITING_FIRST_CONFIRM -> AWAITING_SECOND_CONFIRM!
            ctx_out["confirmation_state"] = STATE_AWAITING_SECOND
            ctx_out["hv_first_confirm_seen"] = True
        return ctx_out

    try:
        final_state = await app.ainvoke({"messages": lc_messages, "step_count": 0})
        final_ai = next(
            (m for m in reversed(final_state["messages"]) if isinstance(m, AIMessage) and m.content),
            None,
        )
        reply = _extract_ai_text(final_ai.content) if final_ai else ""

        # Bounded single-nudge recovery when an actionable, sufficiently specified request
        # produced ZERO tool calls (and the model did not ask a clarifying question).
        if (
            not tool_traces
            and _is_actionable_request(message, confirm_policy)
            and "?" not in reply
        ):
            logger.info(
                "Actionable request produced 0 tool calls on %s:%s; running single bounded recovery nudge.",
                candidate.provider,
                candidate.model,
            )
            nudge_msgs = list(lc_messages)
            if final_ai is not None:
                nudge_msgs.append(final_ai)
            nudge_msgs.append(
                SystemMessage(
                    content=(
                        "RECOVERY INSTRUCTION: The user's request is actionable and sufficiently specified, "
                        "but no MCP tool was called. Call the appropriate MCP tool(s) now as your source of truth. "
                        "Do NOT skip confirmation gates before placing an order, and ask a clarifying question "
                        "only if required details are genuinely missing."
                    )
                )
            )
            final_state = await app.ainvoke({"messages": nudge_msgs, "step_count": 0})
            final_ai = next(
                (m for m in reversed(final_state["messages"]) if isinstance(m, AIMessage) and m.content),
                None,
            )
            reply = _extract_ai_text(final_ai.content) if final_ai else ""

        if not reply:
            raise RuntimeError(f"LLM ({candidate.provider}:{candidate.model}) returned an empty response.")
    except Exception as exc:
        mutated = [tr for tr in tool_traces if tr.get("tool") in MUTATING_TOOLS and tr.get("status") == "ok"]
        if mutated:
            raise _SideEffectOccurredError(
                exc,
                provider=candidate.provider,
                model=candidate.model,
                tool_traces=tool_traces,
                dish_cards=dish_cards,
                order_preview=order_preview,
                order_result=order_result,
                token_usage=token_usage,
                context=_finalize_context(context),
            ) from exc
        raise

    new_context = _finalize_context(context)

    est_cost = estimate_cost_usd(candidate.model, token_usage["input_tokens"], token_usage["output_tokens"])

    return {
        "reply": reply,
        "engine": f"langgraph:{candidate.provider}:{candidate.model}",
        "provider": candidate.provider,
        "model": candidate.model,
        "fallback_used": False,
        "tool_traces": tool_traces,
        "dish_cards": dish_cards,
        "order_preview": order_preview,
        "order_result": order_result,
        "needs_clarification": "?" in reply and not order_preview and not dish_cards,
        "token_usage": token_usage,
        "estimated_cost_usd": est_cost,
        "context": new_context,
    }


async def run_agent_turn(
    *,
    message: str,
    history: list[dict[str, str]],
    bearer_token: str,
    user_profile: dict[str, Any],
    memory_summary: dict[str, Any],
    context: dict[str, Any],
    allow_fallback: bool | None = None,
    preferred_provider: str | None = None,
) -> dict[str, Any]:
    """Run one conversational turn via LangGraph + real MCP tools.

    Strict mode: when `allow_fallback=False`, NO silent deterministic fallback is allowed.
    """
    eff_allow_fallback = settings.ALLOW_DETERMINISTIC_FALLBACK if allow_fallback is None else allow_fallback
    candidates = get_llm_candidates(preferred_provider)

    if not candidates:
        if not eff_allow_fallback:
            raise AppError(
                "LIVE_LLM_NOT_CONFIGURED",
                (
                    "Live LLM mode was requested, but no LLM API key is configured. "
                    "Set GEMINI_API_KEY, GROQ_API_KEY, or OPENROUTER_API_KEY in .env."
                ),
                status_code=503,
            )
        res = await run_deterministic_mcp_turn(
            message=message,
            bearer_token=bearer_token,
            user_profile=user_profile,
            memory_summary=memory_summary,
            context=context,
        )
        res.update(
            {
                "provider": "deterministic_fallback",
                "model": "rule_based_mcp_v1",
                "fallback_used": True,
                "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                "estimated_cost_usd": 0.0,
            }
        )
        return res

    last_errors: list[str] = []
    for cand in candidates:
        for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
            try:
                return await _run_langgraph_with_candidate(
                    candidate=cand,
                    message=message,
                    history=history,
                    bearer_token=bearer_token,
                    user_profile=user_profile,
                    memory_summary=memory_summary,
                    context=context,
                )
            except _SideEffectOccurredError as partial:
                # Never replay the user turn on the same OR another provider after a mutation succeeded!
                executed = ", ".join(
                    f"{t['tool']} ({t['output_summary']})"
                    for t in partial.tool_traces
                    if t.get("status") == "ok"
                )
                logger.warning(
                    "LLM failed after side-effecting tool(s); skipping retry/failover to prevent duplicates: %s",
                    executed,
                )
                # If place_order already succeeded in DB, ALWAYS return a clean verified success
                # receipt (even in strict live mode) so the user never sees a misleading 503 or retries.
                if (
                    isinstance(partial.order_result, dict)
                    and partial.order_result.get("order_id")
                    and partial.order_result.get("status") == "PLACED"
                ):
                    receipt_reply = _format_verified_order_receipt(partial.order_result)
                    est_cost = estimate_cost_usd(
                        partial.model, partial.token_usage["input_tokens"], partial.token_usage["output_tokens"]
                    )
                    return {
                        "reply": receipt_reply,
                        "engine": f"langgraph:{partial.provider}:{partial.model}:verified_receipt",
                        "provider": partial.provider,
                        "model": partial.model,
                        "fallback_used": False,
                        "synthesis_fallback": True,
                        "tool_traces": partial.tool_traces,
                        "dish_cards": partial.dish_cards,
                        "order_preview": partial.order_preview,
                        "order_result": partial.order_result,
                        "needs_clarification": False,
                        "token_usage": partial.token_usage,
                        "estimated_cost_usd": est_cost,
                        "context": partial.context,
                    }
                if not eff_allow_fallback:
                    raise AppError(
                        "LIVE_LLM_PARTIAL_FAILURE",
                        f"Provider failed after executing tool(s) [{executed}]. Stopped retry to prevent duplicate side effects.",
                        status_code=503,
                        details={"executed_tools": partial.tool_traces, "cause": str(partial.cause)[:180]},
                    ) from partial
                summary_reply = (
                    f"I completed these action(s) before a temporary AI error occurred: {executed}. "
                    "I did not retry automatically to avoid duplicate changes. Please check your cart or order status."
                )
                est_cost = estimate_cost_usd(
                    partial.model, partial.token_usage["input_tokens"], partial.token_usage["output_tokens"]
                )
                return {
                    "reply": summary_reply,
                    "engine": f"langgraph:{partial.provider}:{partial.model}:partial",
                    "provider": partial.provider,
                    "model": partial.model,
                    "fallback_used": False,
                    "tool_traces": partial.tool_traces,
                    "dish_cards": partial.dish_cards,
                    "order_preview": partial.order_preview,
                    "order_result": partial.order_result,
                    "needs_clarification": False,
                    "token_usage": partial.token_usage,
                    "estimated_cost_usd": est_cost,
                    "context": partial.context,
                }
            except Exception as exc:
                is_rl = _is_transient_rate_limit(exc)
                err_msg = f"{cand.provider}:{cand.model} attempt={attempt + 1} failed ({type(exc).__name__}: {str(exc)[:180]})"
                if is_rl and attempt < MAX_RATE_LIMIT_RETRIES:
                    backoff = (1.8 * (attempt + 1)) + random.uniform(0.2, 0.7)
                    logger.warning("Transient rate limit; backing off %.2fs — %s", backoff, err_msg)
                    await asyncio.sleep(backoff)
                    continue
                logger.warning("LLM candidate failed — %s", err_msg)
                last_errors.append(err_msg)
                break

    if not eff_allow_fallback:
        raise AppError(
            "LIVE_LLM_FAILED",
            "All configured LLM providers failed and fallback is disabled.",
            status_code=503,
            details={"errors": last_errors},
        )

    res = await run_deterministic_mcp_turn(
        message=message,
        bearer_token=bearer_token,
        user_profile=user_profile,
        memory_summary=memory_summary,
        context=context,
    )
    res.update(
        {
            "provider": "deterministic_fallback",
            "model": "rule_based_mcp_v1",
            "fallback_used": True,
            "llm_fallback_reason": " | ".join(last_errors),
            "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            "estimated_cost_usd": 0.0,
        }
    )
    return res
