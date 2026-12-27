"""Orders REST API endpoints including SSE live order tracking (G3)."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_current_user
from app.database.session import SessionLocal, get_db
from app.models.user import User
from app.schemas import CancelOrderRequest, PlaceOrderRequest, PreviewOrderRequest
from app.services.commerce_service import CommerceService

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("/preview")
def preview_order(
    body: PreviewOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.preview_order(
        db,
        current_user,
        address_id=body.address_id,
        special_notes=body.special_notes,
        hard_budget=body.hard_budget,
    )


@router.post("", status_code=201)
def place_order(
    body: PlaceOrderRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    key = body.idempotency_key or idempotency_key
    return CommerceService.place_order(
        db,
        current_user,
        confirmation_id=body.confirmation_id,
        high_value_confirmed=body.high_value_confirmed,
        idempotency_key=key,
    )


@router.get("")
def list_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"orders": CommerceService.list_orders(db, current_user)}


@router.get("/{order_id}")
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.track_order(db, current_user, order_id=order_id)


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: str,
    body: CancelOrderRequest = CancelOrderRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.cancel_order(db, current_user, order_id=order_id, reason=body.reason)


@router.get("/{order_id}/stream")
async def stream_order_status(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db_init: Session = Depends(get_db),
):
    """Server-Sent Events stream delivering real persisted order status updates."""
    # Validate existence and ownership upfront so HTTP 404/403 is returned immediately
    CommerceService.track_order(db_init, current_user, order_id=order_id)
    user_id = current_user.id

    async def event_generator():
        last_payload = None
        for _ in range(180):  # bounded (~15 min at 5s interval)
            db = SessionLocal()
            try:
                user = db.get(User, user_id)
                if not user:
                    yield {"event": "error", "data": json.dumps({"message": "User not found"})}
                    break
                order = CommerceService.track_order(db, user, order_id=order_id)
            except Exception as exc:
                yield {"event": "error", "data": json.dumps({"message": str(exc)})}
                break
            finally:
                db.close()

            serialized = json.dumps({"status": order["status"], "updated_at": order["updated_at"], "count": len(order["status_history"])})
            if serialized != last_payload:
                last_payload = serialized
                yield {"event": "status", "data": json.dumps(order)}

            if order["status"] in ("DELIVERED", "CANCELLED"):
                yield {"event": "done", "data": json.dumps({"order_id": order["order_id"], "status": order["status"]})}
                break

            await asyncio.sleep(3)

    return EventSourceResponse(event_generator())
