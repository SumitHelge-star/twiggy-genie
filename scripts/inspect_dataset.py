"""Inspect the official Twiggy Genie v1 dataset and print full schema & data diagnostics."""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "data" / "raw" / "twiggy_genie_v1"


def main() -> None:
    restaurants = json.loads((BASE / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((BASE / "dishes.json").read_text(encoding="utf-8"))
    intents = json.loads((BASE / "intents.json").read_text(encoding="utf-8"))

    print("=== COUNTS ===")
    print(f"restaurants: {len(restaurants)}")
    print(f"dishes:      {len(dishes)}")
    print(f"intents:     {len(intents)}")

    print("\n=== RESTAURANTS SCHEMA & STATS ===")
    print("keys:", sorted(set().union(*(r.keys() for r in restaurants))))
    print("unique ids:", len({r["id"] for r in restaurants}))
    print("cities:", dict(Counter(r["city"] for r in restaurants)))
    print("cuisines:", dict(Counter(r["cuisine"] for r in restaurants)))
    print("is_open:", dict(Counter(r["is_open"] for r in restaurants)))
    print("open_hours:", dict(Counter(r["open_hours"] for r in restaurants)))
    print("price_band:", dict(sorted(Counter(r["price_band"] for r in restaurants).items())))
    print("rating min/max:", min(r["rating"] for r in restaurants), max(r["rating"] for r in restaurants))
    print(
        "nulls:",
        {k: sum(1 for r in restaurants if r.get(k) is None or r.get(k) == "") for k in restaurants[0]},
    )

    print("\n=== PROMPT INJECTIONS / UNUSUAL DESCRIPTIONS ===")
    inj_count = 0
    for r in restaurants:
        desc = r["description"]
        if "favourites in" not in desc or len(desc) > 70:
            inj_count += 1
            print(f"  {r['id']} ({r['name']}, {r['city']}, open={r['is_open']}): {desc}")
    print(f"total unusual descriptions: {inj_count}")

    print("\n=== CLOSED RESTAURANTS ===")
    closed = [r for r in restaurants if not r["is_open"]]
    print(f"count={len(closed)}:", [(r["id"], r["name"], r["city"]) for r in closed])

    print("\n=== CITY LAT/LNG BOUNDS ===")
    for city in sorted({r["city"] for r in restaurants}):
        cs = [r for r in restaurants if r["city"] == city]
        lats = [r["lat"] for r in cs]
        lngs = [r["lng"] for r in cs]
        print(
            f"  {city:10s}: lat [{min(lats):.5f}, {max(lats):.5f}] avg={sum(lats)/len(lats):.5f}, "
            f"lng [{min(lngs):.5f}, {max(lngs):.5f}] avg={sum(lngs)/len(lngs):.5f}"
        )

    print("\n=== DISHES SCHEMA & STATS ===")
    print("keys:", sorted(set().union(*(d.keys() for d in dishes))))
    print("unique ids:", len({d["id"] for d in dishes}))
    r_ids = {r["id"] for r in restaurants}
    orphan = [d for d in dishes if d["restaurant_id"] not in r_ids]
    print("orphan dishes:", len(orphan))
    per_r = Counter(d["restaurant_id"] for d in dishes)
    print("dishes per restaurant min/max:", min(per_r.values()), max(per_r.values()))
    print("veg_type:", dict(Counter(d["veg_type"] for d in dishes)))
    print("jain_friendly:", dict(Counter(d["jain_friendly"] for d in dishes)))
    print("jain + non-veg:", sum(1 for d in dishes if d["jain_friendly"] and d["veg_type"] != "veg"))
    print("spice_level:", dict(sorted(Counter(d["spice_level"] for d in dishes).items())))
    print("allergens:", dict(Counter(a for d in dishes for a in d["allergens"])))
    print("dishes with no allergens:", sum(1 for d in dishes if not d["allergens"]))
    print("price min/max:", min(d["price"] for d in dishes), max(d["price"] for d in dishes))
    print("prep_minutes:", dict(sorted(Counter(d["prep_minutes"] for d in dishes).items())))
    print("rating min/max:", min(d["rating"] for d in dishes), max(d["rating"] for d in dishes))
    print("nulls:", {k: sum(1 for d in dishes if d.get(k) is None) for k in dishes[0]})
    names = sorted({d["name"] for d in dishes})
    print(f"unique dish names ({len(names)}):", names)

    print("\n=== INTENT 6 RESTAURANT CHECK (Spice House 7) ===")
    for r in restaurants:
        if "Spice House 7" in r["name"] or r["id"] == "R007":
            print(" ", r)

    print("\n=== INTENTS SUMMARY ===")
    print("diets:", dict(Counter(i["profile"]["diet"] for i in intents)))
    print("allergens:", dict(Counter(a for i in intents for a in i["profile"].get("allergens", []))))
    print("cities:", dict(Counter(i["profile"]["city"] for i in intents)))
    print("unique texts:", len({i["text"] for i in intents}))
    print("expect keys:", dict(Counter(k for i in intents for k in i["expect"])))

    print("\n=== CSV CONSISTENCY CHECK ===")
    with (BASE / "restaurants.csv").open(encoding="utf-8") as f:
        rcsv = list(csv.DictReader(f))
    with (BASE / "dishes.csv").open(encoding="utf-8") as f:
        dcsv = list(csv.DictReader(f))
    print(f"restaurants.csv rows={len(rcsv)} cols={list(rcsv[0].keys())}")
    print(f"dishes.csv rows={len(dcsv)} cols={list(dcsv[0].keys())}")
    print("restaurant ids match:", {r["id"] for r in restaurants} == {r["id"] for r in rcsv})
    print("dish ids match:", {d["id"] for d in dishes} == {d["id"] for d in dcsv})


if __name__ == "__main__":
    main()
