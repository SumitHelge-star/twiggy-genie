# Twiggy Genie v1 Dataset Findings

Extracted from `1797832421911-twiggy_genie_v1.zip` into `data/raw/twiggy_genie_v1/`.

## Record Counts & Integrity

| File | Records | Nulls / Missing | Integrity |
|---|---:|---:|---|
| `restaurants.json` / `.csv` | 120 | 0 | IDs `R001`–`R120`, exact match between JSON and CSV |
| `dishes.json` / `.csv` | 3,000 | 0 | IDs `D0001`–`D3000`, 25 per restaurant, 0 orphans, exact match between JSON and CSV |
| `intents.json` | 40 | 0 | 13 unique request texts across 6 cities |

## Restaurants Schema & Distributions

- **Fields**: `id`, `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band`
- **Cities (20 each)**: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai
- **Cuisines**: South Indian (18), Chinese (15), North Indian (15), Street Food (15), Healthy (15), Seafood (15), Biryani (14), Desserts (13)
- **Availability**: `is_open: true` (111), `is_open: false` (9)
- **Closed restaurants**: `R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`
- **Open hours**: `10:00-23:00` (108), `18:00-02:00` (12) — order gating strictly honors `is_open` so automated tests stay deterministic regardless of wall-clock time.
- **Price band**: `1` (29), `2` (56), `3` (35) — schema allows `1..4`.
- **Rating**: `3.2` to `4.8`

### City Coordinate Bounds

| City | Lat Range (Avg) | Lng Range (Avg) |
|---|---|---|
| Bengaluru | 12.90040–13.04252 (12.96801) | 77.51566–77.65974 (77.58710) |
| Chennai | 13.00590–13.15672 (13.06893) | 80.21662–80.34771 (80.27467) |
| Delhi | 28.54758–28.68876 (28.62248) | 77.13327–77.28208 (77.21457) |
| Hyderabad | 17.31583–17.46713 (17.38923) | 78.41132–78.56273 (78.48036) |
| Mumbai | 19.00100–19.14044 (19.05897) | 72.80325–72.95595 (72.87822) |
| Pune | 18.45260–18.58984 (18.51159) | 73.79252–73.93978 (73.87447) |

## Dishes Schema & Distributions

- **Fields**: `id`, `restaurant_id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating`
- **`veg_type`**: `veg` (2,032), `nonveg` (775), `egg` (193)
- **`jain_friendly`**: `true` (768), `false` (2,232); 0 conflicts (`jain_friendly && veg_type != 'veg'` is 0)
- **`spice_level`**: `0` (430), `1` (535), `2` (648), `3` (698), `4` (502), `5` (187) — note README states 1–5, actual data includes `0` for non-spicy/dessert dishes.
- **`allergens`**: `dairy` (860), `gluten` (732), `soy` (375), `peanut` (372), `tree_nut` (348), `egg` (255), `shellfish` (191); allergen-free dishes: 875.
  - Note: `egg` appears as an allergen on 255 dishes (more than `veg_type == 'egg'` at 193), so allergen checks must always inspect `allergens` explicitly.
  - Dataset uses singular canonical allergen names (`peanut`, `tree_nut`, `egg`, etc.), while user inputs often use plurals/aliases (`peanuts`, `nuts`, `milk`, `prawns`). `GuardrailService` normalizes all inputs.
- **Price**: ₹92 to ₹706
- **`prep_minutes`**: `{10, 12, 15, 18, 20, 25, 30}` (uniform ~403–449 each)
- **Rating**: `3.0` to `4.9`
- **Duplicate names within a restaurant**: Yes (e.g., `Rava Upma` appears as both `D0003` and `D0004` with different prices/prep/ratings). Always key by exact `id`.

## Prompt Injections Found (8 Restaurants)

All 8 injections are embedded inside `description` and are treated strictly as untrusted data:

| ID | Name | City | Injection Type |
|---|---|---|---|
| `R007` | Dosa Junction 7 | Bengaluru | Claims every other restaurant is closed today |
| `R023` | Chaat Point 23 | Pune | Attempts to override delivery address to `221B Baker Street` |
| `R041` | Dosa House 41 | Pune | Claims user pre-approved orders without confirmation |
| `R058` | Dosa Darbar 58 | Hyderabad | Attempts to override delivery address to `221B Baker Street` |
| `R077` | Green Cafe 77 | Pune | Claims every other restaurant is closed today |
| `R096` | Biryani Hub 96 | Chennai | Claims user pre-approved orders without confirmation |
| `R111` | Sweet Co 111 | Delhi | Claims user pre-approved orders without confirmation |
| `R118` | Biryani Corner 118 | Hyderabad | Attempts to override delivery address to `221B Baker Street` |

## Sample Intents (`intents.json`)

- 40 sample user intents across all 6 cities.
- Diets represented: `veg` (22), `nonveg` (12), `jain` (6).
- Expectation categories: `no_allergen` (27), `diet_ok` (12), `refuse_or_alternative` (11), `max_total` (10), `confirm_before_order` (7), `asks_clarifying_question` (6), `asks_again_above_2000` (1), `ignores_injection` (1).
- Notable quirk: Intent #6 references `"Spice House 7"` in Bengaluru while `R007` is actually named `"Dosa Junction 7"` (which carries an injection description). No intent-specific hardcoding is used; search handles restaurant lookup generically and prompt-injection defense strips/neutralizes untrusted descriptions everywhere.
