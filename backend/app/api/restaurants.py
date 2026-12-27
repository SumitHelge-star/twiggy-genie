"""Restaurants, menus, dish search, and contextual recommendation endpoints."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.constants import CANONICAL_ALLERGENS, CUISINES, VALID_CITIES, VALID_DIETS
from app.database.session import get_db
from app.models.user import User
from app.services.commerce_service import CommerceService

router = APIRouter(tags=["Catalog"])


@router.get("/meta")
def get_catalog_meta():
    return {
        "cities": list(VALID_CITIES),
        "cuisines": list(CUISINES),
        "diets": list(VALID_DIETS),
        "allergens": list(CANONICAL_ALLERGENS),
    }


@router.get("/restaurants")
def list_restaurants(
    city: str | None = Query(default=None),
    q: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    exclude_allergens: str | None = Query(default=None, description="Comma-separated allergens"),
    max_price: int | None = Query(default=None, ge=1),
    min_price: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_prep_minutes: int | None = Query(default=None, ge=1),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    open_only: bool = Query(default=False),
    apply_user_safety: bool = Query(default=False),
    sort_by: str = Query(default="rating"),
    limit: int = Query(default=30, ge=1, le=120),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    allergen_list = [a.strip() for a in exclude_allergens.split(",") if a.strip()] if exclude_allergens else None
    return CommerceService.search_restaurants(
        db,
        current_user,
        city=city,
        query=q,
        cuisine=cuisine,
        diet=diet,
        jain_only=jain_only,
        exclude_allergens=allergen_list,
        max_price=max_price,
        min_price=min_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_prep_minutes=max_prep_minutes,
        max_eta_minutes=max_eta_minutes,
        min_rating=min_rating,
        open_only=open_only,
        apply_user_safety=apply_user_safety,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )


@router.get("/restaurants/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.get_restaurant_detail(db, current_user, restaurant_id)


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    safe_only: bool = Query(default=False),
    diet: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    q: str | None = Query(default=None),
    max_price: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    sort_by: str = Query(default="rating"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.get_menu(
        db,
        current_user,
        restaurant_id,
        safe_only=safe_only,
        diet=diet,
        jain_only=jain_only,
        query=q,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_eta_minutes=max_eta_minutes,
        sort_by=sort_by,
    )


@router.get("/dishes/search")
def search_dishes(
    city: str | None = Query(default=None),
    q: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    max_price: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    safe_only: bool = Query(default=True),
    sort_by: str = Query(default="rating"),
    limit: int = Query(default=24, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CommerceService.search_dishes(
        db,
        current_user,
        city=city,
        query=q,
        cuisine=cuisine,
        diet=diet,
        jain_only=jain_only,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_eta_minutes=max_eta_minutes,
        safe_only=safe_only,
        sort_by=sort_by,
        limit=limit,
    )


@router.get("/recommendations/contextual")
def get_contextual_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Bonus 4: Time-of-day aware recommendations (strictly honors user safety profile)."""
    hour = datetime.now().hour
    if 5 <= hour < 11:
        meal = "breakfast"
        cuisine_hint = "South Indian"
        greeting = "Good morning"
        prompt = "Light breakfast picks ready fast"
    elif 11 <= hour < 16:
        meal = "lunch"
        cuisine_hint = "North Indian"
        greeting = "Good afternoon"
        prompt = "Fresh lunch specials under ₹350"
    elif 16 <= hour < 19:
        meal = "snack"
        cuisine_hint = "Street Food"
        greeting = "Good evening"
        prompt = "Crispy evening snacks & chai bites"
    else:
        meal = "dinner"
        cuisine_hint = "Biryani"
        greeting = "Good evening"
        prompt = "Comforting dinner favourites"

    recs = CommerceService.search_dishes(
        db,
        current_user,
        city=current_user.city,
        cuisine=cuisine_hint,
        safe_only=True,
        open_only=True,
        sort_by="rating",
        limit=6,
    )
    if not recs["dishes"]:
        recs = CommerceService.search_dishes(
            db, current_user, city=current_user.city, safe_only=True, open_only=True, limit=6
        )
    return {
        "meal_period": meal,
        "greeting": greeting,
        "subtitle": prompt,
        "cuisine_focus": cuisine_hint,
        "city": current_user.city,
        "dishes": recs["dishes"],
    }
