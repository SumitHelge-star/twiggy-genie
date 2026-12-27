"""Group ordering service (Bonus feature 3) with combined participant dietary/allergen safety."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.constants import normalize_allergen_list, normalize_diet
from app.core.errors import ConflictError, ForbiddenError, GuardrailViolationError, NotFoundError
from app.core.security import generate_group_code
from app.guardrails.service import GuardrailService
from app.models.catalog import Dish, Restaurant
from app.models.group import GroupItem, GroupMember, GroupOrder
from app.models.user import User
from app.services.commerce_service import CommerceService, get_user_default_location
from app.utils.geo import calculate_bill, calculate_delivery_eta


def _diet_strictness(diet: str) -> int:
    # jain > veg > eggetarian > nonveg
    return {"jain": 4, "veg": 3, "eggetarian": 2, "nonveg": 1}.get(normalize_diet(diet) or "nonveg", 1)


def get_group_by_code(db: Session, code: str) -> GroupOrder:
    group = db.scalar(
        select(GroupOrder)
        .execution_options(populate_existing=True)
        .options(selectinload(GroupOrder.members), selectinload(GroupOrder.items).selectinload(GroupItem.dish))
        .where(GroupOrder.code == code.strip())
    )
    if not group:
        raise NotFoundError(f"Group order '{code}' not found.", code="GROUP_NOT_FOUND")
    return group


def serialize_group(db: Session, group: GroupOrder) -> dict[str, Any]:
    rest = db.get(Restaurant, group.restaurant_id) if group.restaurant_id else None
    members_map = {m.user_id: m for m in group.members}
    all_allergens = normalize_allergen_list(
        [a for m in group.members for a in (m.allergens or [])]
    )
    strictest_diet = "nonveg"
    for m in group.members:
        if _diet_strictness(m.diet) > _diet_strictness(strictest_diet):
            strictest_diet = m.diet

    subtotal = 0
    per_member: dict[str, int] = {m.user_id: 0 for m in group.members}
    items_out: list[dict[str, Any]] = []
    for gi in group.items:
        dish = gi.dish or db.get(Dish, gi.dish_id)
        if not dish:
            continue
        line_total = dish.price * gi.quantity
        subtotal += line_total
        per_member[gi.user_id] = per_member.get(gi.user_id, 0) + line_total
        member = members_map.get(gi.user_id)
        items_out.append(
            {
                "id": gi.id,
                "dish_id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "allergens": list(dish.allergens or []),
                "quantity": gi.quantity,
                "unit_price": dish.price,
                "line_total": line_total,
                "added_by_user_id": gi.user_id,
                "added_by_name": member.display_name if member else "Member",
            }
        )

    bill = calculate_bill(subtotal, 3.0) if subtotal > 0 else {"subtotal": 0, "delivery_fee": 0, "platform_fee": 0, "tax": 0, "total": 0}

    return {
        "id": group.id,
        "code": group.code,
        "title": group.title,
        "host_user_id": group.host_user_id,
        "city": group.city,
        "status": group.status,
        "order_id": group.order_id,
        "restaurant": {"id": rest.id, "name": rest.name, "cuisine": rest.cuisine, "is_open": rest.is_open} if rest else None,
        "combined_constraints": {
            "strictest_diet": strictest_diet,
            "combined_allergens": all_allergens,
        },
        "members": [
            {
                "user_id": m.user_id,
                "display_name": m.display_name,
                "diet": m.diet,
                "allergens": list(m.allergens or []),
                "is_host": m.user_id == group.host_user_id,
                "member_subtotal": per_member.get(m.user_id, 0),
            }
            for m in group.members
        ],
        "items": items_out,
        **bill,
    }


def create_group(db: Session, user: User, *, title: str, city: str | None = None, restaurant_id: str | None = None) -> dict[str, Any]:
    rest = None
    if restaurant_id:
        rest = db.get(Restaurant, restaurant_id.upper())
        if not rest:
            raise NotFoundError("Restaurant not found.")
        GuardrailService.check_restaurant_open(rest)

    group = GroupOrder(
        code=generate_group_code(),
        title=title.strip(),
        host_user_id=user.id,
        restaurant_id=rest.id if rest else None,
        city=city or (rest.city if rest else user.city),
        status="OPEN",
    )
    db.add(group)
    db.flush()
    db.add(
        GroupMember(
            group_id=group.id,
            user_id=user.id,
            display_name=user.name,
            diet=user.diet,
            allergens=list(user.allergens or []),
        )
    )
    db.commit()
    return serialize_group(db, get_group_by_code(db, group.code))


def join_group(db: Session, user: User, code: str) -> dict[str, Any]:
    group = get_group_by_code(db, code)
    if group.status != "OPEN":
        raise ConflictError("GROUP_CLOSED", "This group order is no longer accepting participants.")
    existing = next((m for m in group.members if m.user_id == user.id), None)
    if not existing:
        db.add(
            GroupMember(
                group_id=group.id,
                user_id=user.id,
                display_name=user.name,
                diet=user.diet,
                allergens=list(user.allergens or []),
            )
        )
        db.commit()
    return serialize_group(db, get_group_by_code(db, code))


def add_item_to_group(db: Session, user: User, code: str, *, dish_id: str, quantity: int = 1) -> dict[str, Any]:
    group = get_group_by_code(db, code)
    if group.status != "OPEN":
        raise ConflictError("GROUP_CLOSED", "This group order is closed.")
    if not any(m.user_id == user.id for m in group.members):
        raise ForbiddenError("Join the group before adding items.", code="NOT_GROUP_MEMBER")

    GuardrailService.check_quantity(quantity)
    dish = db.get(Dish, dish_id.strip().upper())
    if not dish:
        raise NotFoundError("Dish not found.", code="DISH_NOT_FOUND")
    rest = db.get(Restaurant, dish.restaurant_id)
    if not rest:
        raise NotFoundError("Restaurant not found.")
    GuardrailService.check_restaurant_open(rest)

    if group.restaurant_id and group.restaurant_id != rest.id:
        raise ConflictError(
            "GROUP_DIFFERENT_RESTAURANT",
            f"This group order is ordering from restaurant {group.restaurant_id}.",
        )

    # Check against EVERY participant's allergens and the adding user's diet
    # (Plus warn/block allergen conflicts for the whole table!)
    combined_allergens = normalize_allergen_list(
        [a for m in group.members for a in (m.allergens or [])]
    )
    GuardrailService.enforce_dish_safety(db, user, dish, rest, extra_allergens=combined_allergens)

    group.restaurant_id = rest.id
    existing = next((i for i in group.items if i.dish_id == dish.id and i.user_id == user.id), None)
    if existing:
        new_qty = existing.quantity + quantity
        GuardrailService.check_quantity(new_qty)
        existing.quantity = new_qty
        existing.unit_price = dish.price
    else:
        db.add(
            GroupItem(
                group_id=group.id,
                user_id=user.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=dish.price,
            )
        )
    db.commit()
    return serialize_group(db, get_group_by_code(db, code))


def checkout_group_to_cart(db: Session, user: User, code: str) -> dict[str, Any]:
    """Host loads the group's items into their personal cart to follow the standard preview -> confirm flow."""
    group = get_group_by_code(db, code)
    if group.host_user_id != user.id:
        raise ForbiddenError("Only the group host can initiate checkout.", code="HOST_ONLY")
    if group.status != "OPEN":
        raise ConflictError("GROUP_CLOSED", "This group order is closed.")
    if not group.items:
        raise GuardrailViolationError("GROUP_EMPTY", "Add at least one item before checking out.")

    combined_allergens = normalize_allergen_list(
        [a for m in group.members for a in (m.allergens or [])]
    )
    # Validate ALL items atomically against open status, host diet, and combined participant allergens
    # BEFORE clearing the host's personal cart.
    validated_items: list[tuple[str, int]] = []
    for gi in group.items:
        GuardrailService.check_quantity(gi.quantity)
        dish = db.get(Dish, gi.dish_id)
        if not dish:
            raise NotFoundError(f"Dish '{gi.dish_id}' not found.", code="DISH_NOT_FOUND")
        rest = db.get(Restaurant, dish.restaurant_id)
        if not rest:
            raise NotFoundError("Restaurant not found.", code="RESTAURANT_NOT_FOUND")
        GuardrailService.enforce_dish_safety(db, user, dish, rest, extra_allergens=combined_allergens)
        validated_items.append((gi.dish_id, gi.quantity))

    CommerceService.clear_cart(db, user)
    for did, qty in validated_items:
        CommerceService.add_to_cart(
            db, user, dish_id=did, quantity=qty, replace_restaurant=True, extra_allergens=combined_allergens
        )
    return CommerceService.preview_order(db, user, special_notes=f"Group order {group.code}: {group.title}")
