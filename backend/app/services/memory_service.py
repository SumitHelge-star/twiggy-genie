"""Persistent user preference memory built from real order history (G2)."""
from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy.orm import Session

from app.models.catalog import Restaurant
from app.models.commerce import Order
from app.models.user import User


def update_memory_from_order(db: Session, user: User, order: Order) -> None:
    """Record ordered dishes, restaurants, cuisine, spice, and spend in user memory."""
    mem: dict[str, Any] = dict(user.remembered_preferences or {})

    dish_counts: dict[str, dict[str, Any]] = dict(mem.get("frequent_dishes", {}))
    rest_counts: dict[str, dict[str, Any]] = dict(mem.get("frequent_restaurants", {}))
    cuisine_counts: dict[str, int] = dict(mem.get("cuisines", {}))
    recent_totals: list[int] = list(mem.get("recent_totals", []))
    spice_samples: list[int] = list(mem.get("spice_samples", []))

    rest = db.get(Restaurant, order.restaurant_id)
    if rest:
        rc = rest_counts.get(rest.id, {"restaurant_id": rest.id, "name": rest.name, "cuisine": rest.cuisine, "count": 0})
        rc["count"] = int(rc.get("count", 0)) + 1
        rest_counts[rest.id] = rc
        cuisine_counts[rest.cuisine] = int(cuisine_counts.get(rest.cuisine, 0)) + 1

    for item in order.items_json or []:
        did = item.get("dish_id")
        if not did:
            continue
        dc = dish_counts.get(
            did,
            {
                "dish_id": did,
                "name": item.get("name", did),
                "restaurant_id": order.restaurant_id,
                "restaurant_name": order.restaurant_name,
                "price": item.get("unit_price", 0),
                "count": 0,
            },
        )
        dc["count"] = int(dc.get("count", 0)) + int(item.get("quantity", 1))
        dish_counts[did] = dc
        if item.get("spice_level") is not None:
            spice_samples.append(int(item["spice_level"]))

    recent_totals.append(int(order.total))
    recent_totals = recent_totals[-20:]
    spice_samples = spice_samples[-30:]

    avg_spend = round(sum(recent_totals) / len(recent_totals)) if recent_totals else None
    avg_spice = round(sum(spice_samples) / len(spice_samples)) if spice_samples else user.spice_preference

    top_dishes = sorted(dish_counts.values(), key=lambda x: x["count"], reverse=True)[:10]
    top_restaurants = sorted(rest_counts.values(), key=lambda x: x["count"], reverse=True)[:6]
    top_cuisines = [c for c, _ in Counter(cuisine_counts).most_common(5)]

    user.remembered_preferences = {
        "frequent_dishes": dish_counts,
        "frequent_restaurants": rest_counts,
        "cuisines": cuisine_counts,
        "recent_totals": recent_totals,
        "spice_samples": spice_samples,
        "summary": {
            "usual_dish": top_dishes[0] if top_dishes else None,
            "top_dishes": top_dishes[:5],
            "top_restaurants": top_restaurants[:3],
            "top_cuisines": top_cuisines,
            "typical_budget": avg_spend,
            "typical_spice": avg_spice,
            "total_orders_tracked": len(recent_totals),
        },
    }
    db.add(user)


def get_memory_summary(user: User) -> dict[str, Any]:
    mem = user.remembered_preferences or {}
    return mem.get(
        "summary",
        {
            "usual_dish": None,
            "top_dishes": [],
            "top_restaurants": [],
            "top_cuisines": list(user.preferred_cuisines or []),
            "typical_budget": user.default_budget,
            "typical_spice": user.spice_preference,
            "total_orders_tracked": 0,
        },
    )


def clear_memory(db: Session, user: User) -> dict[str, Any]:
    user.remembered_preferences = {}
    db.add(user)
    db.commit()
    db.refresh(user)
    return get_memory_summary(user)
