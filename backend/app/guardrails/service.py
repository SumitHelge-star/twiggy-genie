"""Central deterministic GuardrailService used by REST API, MCP server, and AI agent."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import normalize_allergen_list, normalize_diet
from app.core.errors import GuardrailViolationError
from app.models.catalog import Dish, Restaurant
from app.models.user import User


@dataclass
class GuardrailVerdict:
    allowed: bool
    violations: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)


class GuardrailService:
    """Deterministic business-logic safety checks — never relies on LLM self-policing."""

    MAX_SINGLE_ITEM_QTY = 50

    @staticmethod
    def is_diet_compatible(diet: str | None, dish: Dish) -> bool:
        """Enforce official dataset dietary rules:
        - jain: requires veg_type == 'veg' AND jain_friendly == True
        - veg: requires veg_type == 'veg'
        - eggetarian: allows 'veg' and 'egg'
        - nonveg: allows 'veg', 'egg', and 'nonveg'
        """
        norm = normalize_diet(diet) or "nonveg"
        veg_type = (dish.veg_type or "").lower()
        if norm == "jain":
            return veg_type == "veg" and bool(dish.jain_friendly)
        if norm == "veg":
            return veg_type == "veg"
        if norm == "eggetarian":
            return veg_type in ("veg", "egg")
        return veg_type in ("veg", "egg", "nonveg")

    @staticmethod
    def find_allergen_conflicts(user_allergens: list[str] | None, dish: Dish) -> list[str]:
        """Return canonical allergens on `dish` that conflict with `user_allergens`.

        Conservative policy:
        - Normalize both user and dish allergens.
        - Also treat `veg_type == 'egg'` as containing allergen `egg` even if omitted.
        - If `dish.allergens` is unexpectedly None while the user has allergies, treat as uncertain conflict.
        """
        required_avoid = set(normalize_allergen_list(user_allergens))
        if not required_avoid:
            return []

        if dish.allergens is None:
            return sorted(required_avoid)

        dish_allergens = set(normalize_allergen_list(list(dish.allergens)))
        if (dish.veg_type or "").lower() == "egg":
            dish_allergens.add("egg")

        return sorted(required_avoid & dish_allergens)

    @classmethod
    def check_quantity(cls, quantity: int) -> None:
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise GuardrailViolationError(
                "INVALID_QUANTITY",
                "Quantity must be a positive whole number.",
                details={"quantity": quantity},
            )
        if quantity > cls.MAX_SINGLE_ITEM_QTY:
            raise GuardrailViolationError(
                "QUANTITY_LIMIT_EXCEEDED",
                f"Maximum allowed quantity per dish is {cls.MAX_SINGLE_ITEM_QTY}.",
                details={"quantity": quantity, "max_quantity": cls.MAX_SINGLE_ITEM_QTY},
            )

    @staticmethod
    def check_restaurant_open(restaurant: Restaurant) -> None:
        if not restaurant.is_open:
            raise GuardrailViolationError(
                "RESTAURANT_CLOSED",
                f"{restaurant.name} ({restaurant.id}) is currently closed and cannot accept orders.",
                details={"restaurant_id": restaurant.id, "open_hours": restaurant.open_hours},
            )

    @classmethod
    def evaluate_dish(
        cls,
        user: User,
        dish: Dish,
        *,
        override_diet: str | None = None,
        extra_allergens: list[str] | None = None,
    ) -> GuardrailVerdict:
        violations: list[dict[str, Any]] = []
        diet = normalize_diet(override_diet) or normalize_diet(user.diet) or "veg"

        if not cls.is_diet_compatible(diet, dish):
            violations.append(
                {
                    "type": "DIET_VIOLATION",
                    "code": "DIET_VIOLATION",
                    "message": (
                        f"'{dish.name}' ({dish.veg_type}, jain_friendly={dish.jain_friendly}) "
                        f"violates your '{diet}' dietary preference."
                    ),
                    "user_diet": diet,
                    "dish_veg_type": dish.veg_type,
                    "dish_jain_friendly": bool(dish.jain_friendly),
                }
            )

        combined_allergens = normalize_allergen_list(list(user.allergens or []) + list(extra_allergens or []))
        conflicts = cls.find_allergen_conflicts(combined_allergens, dish)
        if conflicts:
            violations.append(
                {
                    "type": "ALLERGEN_VIOLATION",
                    "code": "ALLERGEN_CONFLICT",
                    "message": (
                        f"'{dish.name}' contains allergen(s) you avoid: {', '.join(conflicts)}."
                    ),
                    "conflicts": conflicts,
                    "dish_allergens": normalize_allergen_list(list(dish.allergens or [])),
                }
            )

        return GuardrailVerdict(allowed=not violations, violations=violations)

    @classmethod
    def enforce_dish_safety(
        cls,
        db: Session,
        user: User,
        dish: Dish,
        restaurant: Restaurant,
        *,
        extra_allergens: list[str] | None = None,
    ) -> None:
        """Raise GuardrailViolationError (with safe alternatives) if adding/ordering violates rules."""
        if not restaurant.is_open:
            alts = cls.suggest_safe_alternatives(
                db, user, city=restaurant.city, dish_name_hint=dish.name, limit=4
            )
            raise GuardrailViolationError(
                "RESTAURANT_CLOSED",
                f"{restaurant.name} ({restaurant.id}) is currently closed and cannot accept orders.",
                details={"restaurant_id": restaurant.id, "open_hours": restaurant.open_hours},
                alternatives=alts,
            )

        verdict = cls.evaluate_dish(user, dish, extra_allergens=extra_allergens)
        if not verdict.allowed:
            primary = verdict.violations[0]
            alts = cls.suggest_safe_alternatives(
                db,
                user,
                city=restaurant.city,
                dish_name_hint=dish.name,
                preferred_restaurant_id=restaurant.id,
                exclude_dish_id=dish.id,
                max_price=dish.price + 60,
                extra_allergens=extra_allergens,
                limit=4,
            )
            raise GuardrailViolationError(
                primary["code"],
                primary["message"],
                details={"dish_id": dish.id, "dish_name": dish.name, "violations": verdict.violations},
                alternatives=alts,
            )

    @staticmethod
    def evaluate_budget(
        total: int,
        budget: int | None,
        *,
        is_hard_budget: bool = False,
    ) -> dict[str, Any]:
        if budget is None or budget <= 0:
            return {
                "budget": None,
                "remaining_budget": None,
                "within_budget": True,
                "is_hard_budget": False,
                "exceeded_by": 0,
            }
        remaining = budget - total
        return {
            "budget": budget,
            "remaining_budget": remaining,
            "within_budget": total <= budget,
            "is_hard_budget": is_hard_budget,
            "exceeded_by": max(0, total - budget),
        }

    @staticmethod
    def requires_high_value_confirmation(total: int) -> bool:
        return total > settings.HIGH_VALUE_THRESHOLD

    @classmethod
    def suggest_safe_alternatives(
        cls,
        db: Session,
        user: User,
        *,
        city: str,
        dish_name_hint: str = "",
        preferred_restaurant_id: str | None = None,
        exclude_dish_id: str | None = None,
        max_price: int | None = None,
        extra_allergens: list[str] | None = None,
        limit: int = 4,
    ) -> list[dict[str, Any]]:
        """Query open restaurants in the user's city for safe alternative dishes."""
        stmt = (
            select(Dish, Restaurant)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.city == city, Restaurant.is_open.is_(True))
        )
        if exclude_dish_id:
            stmt = stmt.where(Dish.id != exclude_dish_id)
        if max_price is not None:
            stmt = stmt.where(Dish.price <= max_price)

        rows = db.execute(stmt).all()
        hint_tokens = {t for t in dish_name_hint.lower().replace("(", " ").replace(")", " ").split() if len(t) > 2}

        candidates: list[tuple[tuple, dict[str, Any]]] = []
        for dish, rest in rows:
            verdict = cls.evaluate_dish(user, dish, extra_allergens=extra_allergens)
            if not verdict.allowed:
                continue
            name_tokens = set(dish.name.lower().replace("(", " ").replace(")", " ").split())
            overlap = len(hint_tokens & name_tokens) if hint_tokens else 0
            same_rest = 1 if (preferred_restaurant_id and rest.id == preferred_restaurant_id) else 0
            score = (same_rest, overlap, round(dish.rating, 2), -dish.price)
            candidates.append(
                (
                    score,
                    {
                        "dish_id": dish.id,
                        "name": dish.name,
                        "restaurant_id": rest.id,
                        "restaurant_name": rest.name,
                        "price": dish.price,
                        "veg_type": dish.veg_type,
                        "jain_friendly": dish.jain_friendly,
                        "spice_level": dish.spice_level,
                        "allergens": dish.allergens,
                        "rating": dish.rating,
                        "prep_minutes": dish.prep_minutes,
                    },
                )
            )
        candidates.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in candidates[:limit]]
