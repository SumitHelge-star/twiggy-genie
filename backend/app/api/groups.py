"""Group ordering REST API endpoints (Bonus 3)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.group import GroupMember, GroupOrder
from app.models.user import User
from app.schemas import GroupAddItemRequest, GroupCreateRequest
from app.services.group_service import (
    add_item_to_group,
    checkout_group_to_cart,
    create_group,
    get_group_by_code,
    join_group,
    serialize_group,
)

router = APIRouter(prefix="/groups", tags=["Group Orders"])


@router.get("")
def list_my_groups(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    member_gids = db.scalars(select(GroupMember.group_id).where(GroupMember.user_id == current_user.id)).all()
    if not member_gids:
        return {"groups": []}
    groups = db.scalars(
        select(GroupOrder).where(GroupOrder.id.in_(member_gids)).order_by(GroupOrder.created_at.desc())
    ).all()
    return {"groups": [serialize_group(db, get_group_by_code(db, g.code)) for g in groups]}


@router.post("", status_code=201)
def create_new_group(
    body: GroupCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return create_group(db, current_user, title=body.title, city=body.city, restaurant_id=body.restaurant_id)


@router.get("/{code}")
def get_group(code: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    group = get_group_by_code(db, code)
    if not any(m.user_id == current_user.id for m in group.members):
        from app.core.errors import ForbiddenError
        raise ForbiddenError("Join this group order to view participant and cart details.", code="NOT_GROUP_MEMBER")
    return serialize_group(db, group)


@router.post("/{code}/join")
def join_existing_group(
    code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return join_group(db, current_user, code)


@router.post("/{code}/items")
def add_group_item(
    code: str,
    body: GroupAddItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return add_item_to_group(db, current_user, code, dish_id=body.dish_id, quantity=body.quantity)


@router.post("/{code}/checkout")
def checkout_group(
    code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return checkout_group_to_cart(db, current_user, code)
