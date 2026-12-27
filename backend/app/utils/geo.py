"""Distance, travel time, and delivery ETA calculations using Haversine formula."""
from __future__ import annotations

import math

from app.core.config import settings
from app.core.constants import CITY_CENTERS


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two coordinates in kilometers."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def default_city_coords(city: str) -> tuple[float, float]:
    return CITY_CENTERS.get(city, CITY_CENTERS["Bengaluru"])


def calculate_travel_minutes(distance_km: float) -> int:
    """Estimate road travel minutes: apply 1.28x urban winding factor at avg speed."""
    road_km = max(distance_km, 0.4) * 1.28
    speed_kmph = max(settings.AVG_DELIVERY_SPEED_KMPH, 10.0)
    minutes = (road_km / speed_kmph) * 60.0
    return max(5, int(math.ceil(minutes)))


def calculate_delivery_eta(
    prep_minutes: int,
    rest_lat: float,
    rest_lng: float,
    user_lat: float | None,
    user_lng: float | None,
    city: str,
) -> tuple[int, float]:
    """Return (eta_minutes, distance_km). ETA = prep_minutes + travel_minutes."""
    if user_lat is None or user_lng is None:
        user_lat, user_lng = default_city_coords(city)
    dist = round(haversine_km(rest_lat, rest_lng, user_lat, user_lng), 2)
    travel = calculate_travel_minutes(dist)
    return int(prep_minutes) + travel, dist


def calculate_bill(subtotal: int, distance_km: float) -> dict[str, int]:
    """Deterministic server-side bill computation.

    - Delivery fee: ₹0 above free threshold (₹499), else base ₹25 + ₹6/km (capped at ₹65).
    - Platform fee: ₹5 flat.
    - GST/Tax: 5% rounded to nearest rupee.
    """
    if subtotal <= 0:
        return {"subtotal": 0, "delivery_fee": 0, "platform_fee": 0, "tax": 0, "total": 0}
    if subtotal >= settings.DELIVERY_FREE_THRESHOLD:
        delivery_fee = 0
    else:
        delivery_fee = min(65, int(settings.DELIVERY_BASE_FEE + math.ceil(distance_km) * settings.DELIVERY_PER_KM_FEE))
    platform_fee = settings.DELIVERY_PLATFORM_FEE
    tax = int(round(subtotal * settings.DELIVERY_TAX_RATE))
    total = subtotal + delivery_fee + platform_fee + tax
    return {
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "platform_fee": platform_fee,
        "tax": tax,
        "total": total,
    }


def derive_dish_image_key(dish_name: str) -> str:
    """Map dish name (including Combo/Large/Regular/Special variants) to a stable image key."""
    n = dish_name.lower()
    mapping = [
        ("biryani", "biryani"),
        ("mysore masala dosa", "dosa"),
        ("masala dosa", "dosa"),
        ("dosa", "dosa"),
        ("idli", "idli"),
        ("vada pav", "vada_pav"),
        ("medu vada", "medu_vada"),
        ("upma", "upma"),
        ("paratha", "paratha"),
        ("butter chicken", "butter_chicken"),
        ("chettinad chicken", "chicken_curry"),
        ("kathi roll", "kathi_roll"),
        ("kung pao", "chinese_chicken"),
        ("paneer butter masala", "paneer_curry"),
        ("kadai paneer", "paneer_curry"),
        ("paneer tikka salad", "salad"),
        ("quinoa salad", "salad"),
        ("salad", "salad"),
        ("sprouts chaat", "chaat"),
        ("bhel puri", "chaat"),
        ("pani puri", "pani_puri"),
        ("pav bhaji", "pav_bhaji"),
        ("prawn curry", "prawn_curry"),
        ("rogan josh", "mutton_curry"),
        ("dal", "dal"),
        ("chole", "chole"),
        ("khichdi", "khichdi"),
        ("jeera rice", "rice"),
        ("lemon rice", "rice"),
        ("fried rice", "fried_rice"),
        ("hakka noodles", "noodles"),
        ("manchurian", "manchurian"),
        ("egg", "egg"),
        ("gulab jamun", "gulab_jamun"),
        ("rasmalai", "rasmalai"),
        ("peanut chikki", "dessert"),
        ("thali", "thali"),
    ]
    for needle, key in mapping:
        if needle in n:
            return key
    return "indian_food"
