"""Domain constants derived from the official Twiggy Genie v1 dataset."""
from __future__ import annotations

VALID_CITIES: tuple[str, ...] = (
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Pune",
    "Chennai",
)

CITY_ALIASES: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "ncr": "Delhi",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "pune": "Pune",
    "poona": "Pune",
    "chennai": "Chennai",
    "madras": "Chennai",
}

# Average city centroids computed directly from the 20 restaurants per city in restaurants.json.
# Used as the default user location when no custom address coordinates are supplied.
CITY_CENTERS: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.96801, 77.58710),
    "Mumbai": (19.05897, 72.87822),
    "Delhi": (28.62248, 77.21457),
    "Hyderabad": (17.38923, 78.48036),
    "Pune": (18.51159, 73.87447),
    "Chennai": (13.06893, 80.27467),
}

# Canonical dietary values supported by profile and API
VALID_DIETS: tuple[str, ...] = ("veg", "nonveg", "jain", "eggetarian")

DIET_ALIASES: dict[str, str] = {
    "veg": "veg",
    "vegetarian": "veg",
    "v": "veg",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "non vegetarian": "nonveg",
    "non-vegetarian": "nonveg",
    "jain": "jain",
    "eggetarian": "eggetarian",
    "egg": "eggetarian",
    "eggitarian": "eggetarian",
    "ovo-vegetarian": "eggetarian",
}

# Canonical allergen names matching dishes.json exactly
CANONICAL_ALLERGENS: tuple[str, ...] = (
    "peanut",
    "tree_nut",
    "dairy",
    "gluten",
    "soy",
    "egg",
    "shellfish",
)

ALLERGEN_ALIASES: dict[str, str] = {
    # peanut
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "moongfali": "peanut",
    "mungfali": "peanut",
    # tree_nut
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "pistachio": "tree_nut",
    "pistachios": "tree_nut",
    "kaju": "tree_nut",
    "badam": "tree_nut",
    # dairy
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "cream": "dairy",
    "paneer": "dairy",
    "curd": "dairy",
    "yogurt": "dairy",
    "doodh": "dairy",
    # gluten
    "gluten": "gluten",
    "wheat": "gluten",
    "maida": "gluten",
    "atta": "gluten",
    "barley": "gluten",
    "rye": "gluten",
    "bread": "gluten",
    # soy
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "tofu": "soy",
    "soy sauce": "soy",
    # egg
    "egg": "egg",
    "eggs": "egg",
    "anda": "egg",
    "ande": "egg",
    # shellfish
    "shellfish": "shellfish",
    "shrimp": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "mussel": "shellfish",
    "mussels": "shellfish",
    "oyster": "shellfish",
    "squid": "shellfish",
    "calamari": "shellfish",
    "seafood": "shellfish",
}

ORDER_STATUSES: tuple[str, ...] = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
)

ACTIVE_ORDER_FLOW: tuple[str, ...] = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
)

# Cancellation allowed only before food leaves for delivery
CANCELLABLE_STATUSES: frozenset[str] = frozenset({"PLACED", "ACCEPTED", "PREPARING"})

# Valid forward lifecycle transitions
ALLOWED_STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    "PLACED": frozenset({"ACCEPTED", "CANCELLED"}),
    "ACCEPTED": frozenset({"PREPARING", "CANCELLED"}),
    "PREPARING": frozenset({"OUT_FOR_DELIVERY", "CANCELLED"}),
    "OUT_FOR_DELIVERY": frozenset({"DELIVERED"}),
    "DELIVERED": frozenset(),
    "CANCELLED": frozenset(),
}

CUISINES: tuple[str, ...] = (
    "South Indian",
    "North Indian",
    "Biryani",
    "Chinese",
    "Street Food",
    "Healthy",
    "Seafood",
    "Desserts",
)


def normalize_city(value: str | None) -> str | None:
    if not value:
        return None
    key = value.strip().lower()
    if key in CITY_ALIASES:
        return CITY_ALIASES[key]
    for c in VALID_CITIES:
        if c.lower() == key:
            return c
    return None


def normalize_diet(value: str | None) -> str | None:
    if not value:
        return None
    key = value.strip().lower()
    return DIET_ALIASES.get(key)


def normalize_allergen(value: str) -> str:
    key = value.strip().lower().replace("-", "_")
    if key in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[key]
    key_space = key.replace("_", " ")
    if key_space in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[key_space]
    # Singularize simple trailing 's'
    if key.endswith("s") and key[:-1] in CANONICAL_ALLERGENS:
        return key[:-1]
    return key


def normalize_allergen_list(values: list[str] | None) -> list[str]:
    if not values:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for raw in values:
        if not raw or not str(raw).strip():
            continue
        norm = normalize_allergen(str(raw))
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out
