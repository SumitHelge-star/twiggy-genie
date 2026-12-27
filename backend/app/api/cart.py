"""Cart REST API endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas import AddToCartRequest, UpdateCartItemRequest
from app.services.commerce_service import CommerceService

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get("")
def get_cart(
    hard_budget: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.view_cart(db, current_user, hard_budget=hard_budget)


@router.post("/items")
def add_cart_item(
    body: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.add_to_cart(
        db,
        current_user,
        dish_id=body.dish_id,
        quantity=body.quantity,
        special_instructions=body.special_instructions,
        replace_restaurant=body.replace_restaurant,
    )


@router.patch("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    body: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.update_cart_item(db, current_user, dish_id=dish_id, quantity=body.quantity)


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.remove_from_cart(db, current_user, dish_id=dish_id)


@router.delete("")
def clear_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return CommerceService.clear_cart(db, current_user)
