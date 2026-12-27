"""Conversational AI chat endpoints with SSE streaming and tool trace visibility (G1)."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from sse_starlette.sse import EventSourceResponse

from app.agents.confirmation_state import reconcile_pending_confirmation
from app.agents.graph import run_agent_turn
from app.api.deps import get_current_user
from app.core.errors import AppError
from app.database.session import SessionLocal, get_db
from app.models.chat import Conversation, Message
from app.models.user import User
from app.schemas import ChatSendRequest, ConversationCreateRequest
from app.services.memory_service import get_memory_summary

router = APIRouter(prefix="/chat", tags=["Chat"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _serialize_conversation(conv: Conversation, *, include_messages: bool = False) -> dict:
    data = {
        "id": conv.id,
        "title": conv.title,
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }
    if include_messages:
        data["messages"] = [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "metadata": dict(m.metadata_json or {}),
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in conv.messages
        ]
    return data


def _extract_raw_token(authorization: str | None) -> str:
    if not authorization:
        return ""
    raw = authorization.strip()
    if raw.lower().startswith("bearer "):
        return raw[7:].strip()
    return raw


@router.get("/conversations")
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(40)
    ).all()
    return {"conversations": [_serialize_conversation(c) for c in convs]}


@router.post("/conversations", status_code=201)
def create_conversation(
    body: ConversationCreateRequest = ConversationCreateRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = Conversation(user_id=current_user.id, title=body.title.strip() or "New order chat")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return _serialize_conversation(conv, include_messages=False)


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.scalar(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
    )
    if not conv:
        from app.core.errors import NotFoundError
        raise NotFoundError("Conversation not found.")
    return _serialize_conversation(conv, include_messages=True)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.scalar(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
    )
    if not conv:
        from app.core.errors import NotFoundError
        raise NotFoundError("Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"ok": True, "deleted_id": conversation_id}


def _prepare_turn(db: Session, user: User, body: ChatSendRequest) -> tuple[Conversation, list[dict[str, str]], dict, dict, dict]:
    conv: Conversation | None = None
    if body.conversation_id:
        conv = db.scalar(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == body.conversation_id, Conversation.user_id == user.id)
        )
        if not conv:
            from app.core.errors import NotFoundError
            raise NotFoundError("Conversation not found.", code="CONVERSATION_NOT_FOUND")
    if not conv:
        title = body.message.strip()[:56] + ("..." if len(body.message.strip()) > 56 else "")
        conv = Conversation(user_id=user.id, title=title or "New order chat", context_json={})
        db.add(conv)
        db.flush()
        db.refresh(conv)
        history: list[dict[str, str]] = []
    else:
        history = [{"role": m.role, "content": m.content} for m in conv.messages[-16:]]
        if conv.title == "New order chat":
            conv.title = body.message.strip()[:56] + ("..." if len(body.message.strip()) > 56 else "")

    db.add(
        Message(
            conversation_id=conv.id,
            user_id=user.id,
            role="user",
            content=body.message.strip(),
            metadata_json={},
        )
    )
    conv.updated_at = _utcnow()
    db.commit()
    db.refresh(conv)

    user_profile = {
        "id": user.id,
        "name": user.name,
        "city": user.city,
        "diet": user.diet,
        "allergens": list(user.allergens or []),
        "default_budget": user.default_budget,
        "spice_preference": user.spice_preference,
    }
    memory = get_memory_summary(user)
    clean_ctx, inv_reason = reconcile_pending_confirmation(db, user.id, dict(conv.context_json or {}))
    if inv_reason:
        clean_ctx["last_confirmation_invalidation"] = inv_reason
        conv.context_json = clean_ctx
        db.add(conv)
        db.commit()
    return conv, history, user_profile, memory, clean_ctx


def _save_assistant_message(db: Session, conv_id: str, user_id: str, result: dict) -> Message:
    conv = db.get(Conversation, conv_id)
    meta = {
        "engine": result.get("engine"),
        "provider": result.get("provider"),
        "model": result.get("model"),
        "fallback_used": bool(result.get("fallback_used")),
        "synthesis_fallback": bool(result.get("synthesis_fallback")),
        "token_usage": result.get("token_usage") or {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        "estimated_cost_usd": float(result.get("estimated_cost_usd") or 0.0),
        "tool_traces": result.get("tool_traces", []),
        "dish_cards": result.get("dish_cards", []),
        "order_preview": result.get("order_preview"),
        "order_result": result.get("order_result"),
        "needs_clarification": bool(result.get("needs_clarification")),
        "llm_fallback_reason": result.get("llm_fallback_reason"),
    }
    msg = Message(
        conversation_id=conv_id,
        user_id=user_id,
        role="assistant",
        content=result.get("reply", ""),
        metadata_json=meta,
    )
    db.add(msg)
    if conv:
        conv.context_json = result.get("context", {})
        conv.updated_at = _utcnow()
        db.add(conv)
    db.commit()
    db.refresh(msg)
    return msg


@router.post("/send")
async def chat_send(
    body: ChatSendRequest,
    authorization: str | None = Header(default=None),
    x_require_live_llm: str | None = Header(default=None, alias="X-Require-Live-LLM"),
    x_llm_provider: str | None = Header(default=None, alias="X-LLM-Provider"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bearer = _extract_raw_token(authorization)
    require_live = (x_require_live_llm or "").strip().lower() in ("1", "true", "yes")
    conv, history, user_profile, memory, context = _prepare_turn(db, current_user, body)

    result = await run_agent_turn(
        message=body.message.strip(),
        history=history,
        bearer_token=bearer,
        user_profile=user_profile,
        memory_summary=memory,
        context=context,
        allow_fallback=False if require_live else None,
        preferred_provider=x_llm_provider or None,
    )
    msg = _save_assistant_message(db, conv.id, current_user.id, result)
    return {
        "conversation_id": conv.id,
        "message": {
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "metadata": dict(msg.metadata_json or {}),
            "created_at": msg.created_at.isoformat() if msg.created_at else None,
        },
        "engine": result.get("engine"),
        "provider": result.get("provider"),
        "model": result.get("model"),
        "fallback_used": bool(result.get("fallback_used")),
        "synthesis_fallback": bool(result.get("synthesis_fallback")),
        "token_usage": result.get("token_usage") or {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        "estimated_cost_usd": float(result.get("estimated_cost_usd") or 0.0),
        "tool_traces": result.get("tool_traces", []),
        "dish_cards": result.get("dish_cards", []),
        "order_preview": result.get("order_preview"),
        "order_result": result.get("order_result"),
    }


@router.post("/stream")
async def chat_stream(
    body: ChatSendRequest,
    authorization: str | None = Header(default=None),
    current_user: User = Depends(get_current_user),
):
    """Stream SSE events: conversation -> status -> tool_trace* -> cards -> preview/order -> delta* -> done."""
    bearer = _extract_raw_token(authorization)
    user_id = current_user.id

    async def event_gen():
        db = SessionLocal()
        try:
            user = db.get(User, user_id)
            if not user:
                yield {"event": "error", "data": json.dumps({"message": "User not found"})}
                return
            conv, history, user_profile, memory, context = _prepare_turn(db, user, body)
            conv_id = conv.id
            yield {"event": "conversation", "data": json.dumps({"conversation_id": conv_id, "title": conv.title})}
            yield {"event": "status", "data": json.dumps({"text": "Checking restaurants & safety rules via MCP..."})}
        finally:
            db.close()

        try:
            result = await run_agent_turn(
                message=body.message.strip(),
                history=history,
                bearer_token=bearer,
                user_profile=user_profile,
                memory_summary=memory,
                context=context,
            )
        except AppError as exc:
            yield {"event": "error", "data": json.dumps(exc.to_dict())}
            return
        except Exception as exc:
            yield {
                "event": "error",
                "data": json.dumps(
                    {
                        "error": True,
                        "code": "CHAT_ERROR",
                        "message": f"Failed to process chat turn ({type(exc).__name__}).",
                    }
                ),
            }
            return

        # Emit real MCP tool traces
        for trace in result.get("tool_traces", []):
            yield {"event": "tool_trace", "data": json.dumps(trace)}

        if result.get("dish_cards"):
            yield {"event": "dish_cards", "data": json.dumps(result["dish_cards"])}

        if result.get("order_preview"):
            yield {"event": "order_preview", "data": json.dumps(result["order_preview"])}

        if result.get("order_result"):
            yield {"event": "order_result", "data": json.dumps(result["order_result"])}

        # Stream assistant text progressively for smooth UX
        reply_text = result.get("reply", "")
        words = reply_text.split(" ")
        chunk_size = 4
        for idx in range(0, len(words), chunk_size):
            piece = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                piece += " "
            yield {"event": "delta", "data": json.dumps({"text": piece})}
            await asyncio.sleep(0.015)

        db2 = SessionLocal()
        try:
            msg = _save_assistant_message(db2, conv_id, user_id, result)
            msg_id = msg.id
        finally:
            db2.close()

        yield {
            "event": "done",
            "data": json.dumps(
                {
                    "conversation_id": conv_id,
                    "message_id": msg_id,
                    "engine": result.get("engine"),
                    "provider": result.get("provider"),
                    "model": result.get("model"),
                    "fallback_used": bool(result.get("fallback_used")),
                    "token_usage": result.get("token_usage") or {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                    "estimated_cost_usd": float(result.get("estimated_cost_usd") or 0.0),
                    "tool_count": len(result.get("tool_traces", [])),
                }
            ),
        }

    return EventSourceResponse(event_gen())
