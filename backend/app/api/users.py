"""User profile, address, favourites, and preference memory endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.constants import CITY_CENTERS
from app.core.errors import NotFoundError
from app.database.session import get_db
from app.models.catalog import Dish, Restaurant
from app.models.user import Address, User
from app.schemas import AddressCreateRequest, AddressResponse, ProfileUpdateRequest, UserResponse
from app.services.commerce_service import get_user_default_location, serialize_dish, serialize_restaurant
from app.services.memory_service import clear_memory, get_memory_summary

router = APIRouter(prefix="/users", tags=["Users"])


def _user_with_addresses(db: Session, user_id: str) -> User:
    return db.scalar(select(User).options(selectinload(User.addresses)).where(User.id == user_id))  # type: ignore[return-value]


@router.get("/profile", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UserResponse.model_validate(_user_with_addresses(db, current_user.id))


@router.patch("/profile", response_model=UserResponse)
def update_profile(
    body: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = body.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field == "default_budget" and value == 0:
            setattr(current_user, field, None)
        else:
            setattr(current_user, field, value)
    db.add(current_user)
    db.commit()
    return UserResponse.model_validate(_user_with_addresses(db, current_user.id))


@router.get("/addresses", response_model=list[AddressResponse])
def list_addresses(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Address).where(Address.user_id == current_user.id)).all()


@router.post("/addresses", response_model=AddressResponse, status_code=201)
def add_address(
    body: AddressCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.is_default:
        existing = db.scalars(select(Address).where(Address.user_id == current_user.id)).all()
        for a in existing:
            a.is_default = False
    default_lat, default_lng = CITY_CENTERS.get(body.city, CITY_CENTERS["Bengaluru"])
    addr = Address(
        user_id=current_user.id,
        label=body.label,
        line1=body.line1,
        city=body.city,
        lat=body.lat if body.lat is not None else default_lat,
        lng=body.lng if body.lng is not None else default_lng,
        is_default=body.is_default,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return addr


@router.delete("/addresses/{address_id}")
def delete_address(
    address_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    addr = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == current_user.id))
    if not addr:
        raise NotFoundError("Address not found.")
    db.delete(addr)
    db.commit()
    return {"ok": True, "deleted_id": address_id}


@router.get("/favourites")
def get_favourites(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user_loc = get_user_default_location(db, current_user)
    fav_r_ids = list(current_user.favourite_restaurant_ids or [])
    fav_d_ids = list(current_user.favourite_dish_ids or [])

    restaurants = []
    if fav_r_ids:
        rows = db.scalars(select(Restaurant).where(Restaurant.id.in_(fav_r_ids))).all()
        restaurants = [serialize_restaurant(r, user_loc) for r in rows]

    dishes = []
    if fav_d_ids:
        rows = db.execute(
            select(Dish, Restaurant)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Dish.id.in_(fav_d_ids))
        ).all()
        dishes = [serialize_dish(d, r, current_user, user_loc) for d, r in rows]

    return {"restaurants": restaurants, "dishes": dishes}


@router.post("/favourites/restaurants/{restaurant_id}")
def toggle_favourite_restaurant(
    restaurant_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rid = restaurant_id.upper()
    if not db.get(Restaurant, rid):
        raise NotFoundError("Restaurant not found.")
    favs = list(current_user.favourite_restaurant_ids or [])
    if rid in favs:
        favs.remove(rid)
        added = False
    else:
        favs.append(rid)
        added = True
    current_user.favourite_restaurant_ids = favs
    db.commit()
    return {"restaurant_id": rid, "is_favourite": added, "favourite_restaurant_ids": favs}


@router.post("/favourites/dishes/{dish_id}")
def toggle_favourite_dish(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    did = dish_id.upper()
    if not db.get(Dish, did):
        raise NotFoundError("Dish not found.")
    favs = list(current_user.favourite_dish_ids or [])
    if did in favs:
        favs.remove(did)
        added = False
    else:
        favs.append(did)
        added = True
    current_user.favourite_dish_ids = favs
    db.commit()
    return {"dish_id": did, "is_favourite": added, "favourite_dish_ids": favs}


@router.get("/memory")
def get_user_memory(current_user: User = Depends(get_current_user)):
    return {"memory": get_memory_summary(current_user)}


@router.delete("/memory")
def reset_user_memory(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"ok": True, "memory": clear_memory(db, current_user)}
