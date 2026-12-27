"""Idempotent database seeding script for the official Twiggy Genie v1 dataset."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import CITY_CENTERS, normalize_allergen_list
from app.core.security import hash_password
from app.database.session import SessionLocal, init_db
from app.guardrails.sanitizer import detect_prompt_injection
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart
from app.models.user import Address, User
from app.utils.geo import derive_dish_image_key

logger = logging.getLogger(__name__)


def seed_database(db: Session | None = None, *, create_demo_user: bool | None = None) -> dict[str, int]:
    """Load restaurants.json and dishes.json idempotently preserving exact official IDs.

    Demo user creation is automatically DISABLED in production unless explicitly enabled.
    """
    if create_demo_user is None:
        create_demo_user = settings.demo_user_enabled
    owns_session = db is None
    if db is None:
        init_db()
        db = SessionLocal()

    try:
        dataset_dir = Path(settings.DATASET_DIR)
        restaurants_path = dataset_dir / "restaurants.json"
        dishes_path = dataset_dir / "dishes.json"

        if not restaurants_path.exists() or not dishes_path.exists():
            raise FileNotFoundError(
                f"Official dataset files not found in {dataset_dir}. "
                "Expected restaurants.json and dishes.json."
            )

        restaurants_data = json.loads(restaurants_path.read_text(encoding="utf-8"))
        dishes_data = json.loads(dishes_path.read_text(encoding="utf-8"))

        existing_r = {r.id: r for r in db.scalars(select(Restaurant)).all()}
        r_inserted = 0
        r_updated = 0
        flagged_injections = 0

        for item in restaurants_data:
            flagged = bool(detect_prompt_injection(item.get("description", "")))
            if flagged:
                flagged_injections += 1
            if item["id"] in existing_r:
                r = existing_r[item["id"]]
                r.name = item["name"]
                r.city = item["city"]
                r.cuisine = item["cuisine"]
                r.description = item.get("description", "")
                r.lat = float(item["lat"])
                r.lng = float(item["lng"])
                r.rating = float(item["rating"])
                r.open_hours = item.get("open_hours", "10:00-23:00")
                r.is_open = bool(item["is_open"])
                r.price_band = int(item.get("price_band", 2))
                r.is_flagged_injection = flagged
                r_updated += 1
            else:
                db.add(
                    Restaurant(
                        id=item["id"],
                        name=item["name"],
                        city=item["city"],
                        cuisine=item["cuisine"],
                        description=item.get("description", ""),
                        lat=float(item["lat"]),
                        lng=float(item["lng"]),
                        rating=float(item["rating"]),
                        open_hours=item.get("open_hours", "10:00-23:00"),
                        is_open=bool(item["is_open"]),
                        price_band=int(item.get("price_band", 2)),
                        is_flagged_injection=flagged,
                    )
                )
                r_inserted += 1

        db.flush()

        existing_d = {d.id: d for d in db.scalars(select(Dish)).all()}
        d_inserted = 0
        d_updated = 0

        for item in dishes_data:
            norm_allergens = normalize_allergen_list(item.get("allergens", []))
            img_key = derive_dish_image_key(item["name"])
            if item["id"] in existing_d:
                d = existing_d[item["id"]]
                d.restaurant_id = item["restaurant_id"]
                d.name = item["name"]
                d.veg_type = item["veg_type"]
                d.jain_friendly = bool(item["jain_friendly"])
                d.spice_level = int(item["spice_level"])
                d.allergens = norm_allergens
                d.price = int(item["price"])
                d.prep_minutes = int(item["prep_minutes"])
                d.rating = float(item["rating"])
                d.image_key = img_key
                d_updated += 1
            else:
                db.add(
                    Dish(
                        id=item["id"],
                        restaurant_id=item["restaurant_id"],
                        name=item["name"],
                        veg_type=item["veg_type"],
                        jain_friendly=bool(item["jain_friendly"]),
                        spice_level=int(item["spice_level"]),
                        allergens=norm_allergens,
                        price=int(item["price"]),
                        prep_minutes=int(item["prep_minutes"]),
                        rating=float(item["rating"]),
                        image_key=img_key,
                    )
                )
                d_inserted += 1

        if create_demo_user:
            demo_email = "aarav@twiggygenie.ai"
            demo = db.scalar(select(User).where(User.email == demo_email))
            if not demo:
                demo = User(
                    email=demo_email,
                    name="Aarav Sharma",
                    password_hash=hash_password("Twiggy@2026"),
                    role="user",
                    is_eval=False,
                    city="Bengaluru",
                    diet="veg",
                    allergens=["peanut"],
                    default_budget=400,
                    spice_preference=3,
                    preferred_cuisines=["South Indian", "North Indian"],
                    is_onboarded=True,
                )
                db.add(demo)
                db.flush()
                lat, lng = CITY_CENTERS["Bengaluru"]
                db.add(
                    Address(
                        user_id=demo.id,
                        label="Home",
                        line1="42 Indiranagar 100 Feet Rd, Bengaluru",
                        city="Bengaluru",
                        lat=lat,
                        lng=lng,
                        is_default=True,
                    )
                )
                db.add(Cart(user_id=demo.id, version=1))

        db.commit()

        r_total = db.scalar(select(func.count(Restaurant.id))) or 0
        d_total = db.scalar(select(func.count(Dish.id))) or 0
        stats = {
            "restaurants_total": r_total,
            "restaurants_inserted": r_inserted,
            "restaurants_updated": r_updated,
            "dishes_total": d_total,
            "dishes_inserted": d_inserted,
            "dishes_updated": d_updated,
            "flagged_injections": flagged_injections,
        }
        logger.info("Seed completed: %s", stats)
        return stats
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = seed_database()
    print(json.dumps(result, indent=2))
