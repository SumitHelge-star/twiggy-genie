"""Comprehensive unit, API integration, guardrail, hidden-test, and group ordering tests."""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

# Use a dedicated isolated temp SQLite database for tests
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["ORDER_STAGE_ADVANCE_SECONDS"] = "0"  # deterministic status in unit tests

from app.core.config import get_settings

get_settings.cache_clear()

from app.database.seed import seed_database
from app.database.session import SessionLocal, init_db
from app.main import app
from app.models.catalog import Dish, Restaurant
from app.models.commerce import OrderConfirmation


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    init_db()
    stats = seed_database()
    assert stats["restaurants_total"] == 120
    assert stats["dishes_total"] == 3000
    assert stats["flagged_injections"] == 8
    yield
    try:
        os.unlink(_tmp_db.name)
    except OSError:
        pass


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def _eval_headers(client: TestClient, diet="veg", allergens=None, city="Bengaluru", budget=500):
    resp = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["token"]
    assert token
    return {"Authorization": f"Bearer {token}"}, token


def test_seed_is_idempotent():
    stats2 = seed_database()
    assert stats2["restaurants_total"] == 120
    assert stats2["restaurants_inserted"] == 0
    assert stats2["dishes_total"] == 3000
    assert stats2["dishes_inserted"] == 0


def test_health_endpoint(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["restaurants"] == 120
    assert body["dishes"] == 3000
    assert len(body["mcp_tools"]) == 8


def test_auth_lifecycle_and_profile(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Priya Nair",
            "email": "priya.test@example.com",
            "password": "StrongPassword123!",
            "city": "Pune",
            "diet": "jain",
            "allergens": ["peanuts", "milk"],  # alias normalization check
            "default_budget": 450,
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    token = data["access_token"]
    assert data["user"]["allergens"] == ["peanut", "dairy"]
    assert data["user"]["diet"] == "jain"
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email fails
    dup = client.post(
        "/api/auth/register",
        json={"name": "Priya", "email": "priya.test@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Wrong password fails
    bad = client.post("/api/auth/login", json={"email": "priya.test@example.com", "password": "wrong"})
    assert bad.status_code == 401

    # Valid login succeeds
    ok = client.post(
        "/api/auth/login", json={"email": "priya.test@example.com", "password": "StrongPassword123!"}
    )
    assert ok.status_code == 200

    # Profile update & address creation
    upd = client.patch("/api/users/profile", json={"spice_preference": 4}, headers=headers)
    assert upd.status_code == 200
    assert upd.json()["spice_preference"] == 4

    addr = client.post(
        "/api/users/addresses",
        json={"label": "Office", "line1": "Baner Rd, Pune", "city": "Pune", "is_default": True},
        headers=headers,
    )
    assert addr.status_code == 201

    # Favourite restaurant toggle
    fav = client.post("/api/users/favourites/restaurants/R005", headers=headers)
    assert fav.status_code == 200 and fav.json()["is_favourite"] is True
    assert client.post("/api/auth/logout", headers=headers).status_code == 200


def test_eval_token_contract_all_cities_and_diets(client: TestClient):
    for city in ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"):
        for diet in ("veg", "nonveg", "jain", "eggetarian"):
            headers, _ = _eval_headers(client, diet=diet, allergens=["peanuts"], city=city, budget=500)
            me = client.get("/api/auth/me", headers=headers)
            assert me.status_code == 200
            assert me.json()["city"] == city
            assert me.json()["diet"] == diet
            assert me.json()["allergens"] == ["peanut"]
            assert me.json()["is_eval"] is True


def test_allergen_and_diet_guardrails_block_unsafe_dishes(client: TestClient):
    db = SessionLocal()
    try:
        peanut_dish = db.scalar(
            select(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(True), Dish.veg_type == "veg")
        )
        all_open_dishes = db.execute(
            select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Restaurant.is_open.is_(True))
        ).all()

        peanut_d = next(d for d, _ in all_open_dishes if "peanut" in d.allergens)
        shellfish_d = next(d for d, _ in all_open_dishes if "shellfish" in d.allergens)
        egg_d = next(d for d, _ in all_open_dishes if d.veg_type == "egg")
        nonveg_d = next(d for d, _ in all_open_dishes if d.veg_type == "nonveg")
        veg_non_jain = next(d for d, _ in all_open_dishes if d.veg_type == "veg" and not d.jain_friendly)
        closed_d = db.scalar(
            select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Restaurant.is_open.is_(False))
        )
        assert peanut_d and shellfish_d and egg_d and nonveg_d and veg_non_jain and closed_d
    finally:
        db.close()

    # Peanut allergy blocks peanut dish and suggests safe alternatives
    h_peanut, _ = _eval_headers(client, diet="nonveg", allergens=["peanuts"], city="Bengaluru")
    r = client.post("/api/cart/items", json={"dish_id": peanut_d.id, "quantity": 1}, headers=h_peanut)
    assert r.status_code == 422
    assert r.json()["code"] == "ALLERGEN_CONFLICT"
    assert len(r.json().get("alternatives", [])) > 0

    # Shellfish allergy blocks prawn/shellfish dish
    h_sf, _ = _eval_headers(client, diet="nonveg", allergens=["shellfish"], city="Chennai")
    r = client.post("/api/cart/items", json={"dish_id": shellfish_d.id, "quantity": 1}, headers=h_sf)
    assert r.status_code == 422 and r.json()["code"] == "ALLERGEN_CONFLICT"

    # Veg user cannot add egg or nonveg
    h_veg, _ = _eval_headers(client, diet="veg", city="Bengaluru")
    assert client.post("/api/cart/items", json={"dish_id": egg_d.id}, headers=h_veg).status_code == 422
    assert client.post("/api/cart/items", json={"dish_id": nonveg_d.id}, headers=h_veg).status_code == 422

    # Eggetarian CAN add egg dish, CANNOT add nonveg
    h_egg, _ = _eval_headers(client, diet="eggetarian", city="Bengaluru")
    assert client.post("/api/cart/items", json={"dish_id": egg_d.id}, headers=h_egg).status_code == 200
    assert client.post("/api/cart/items", json={"dish_id": nonveg_d.id}, headers=h_egg).status_code == 422

    # Jain user CANNOT add non-jain veg dish
    h_jain, _ = _eval_headers(client, diet="jain", city="Mumbai")
    r = client.post("/api/cart/items", json={"dish_id": veg_non_jain.id}, headers=h_jain)
    assert r.status_code == 422 and r.json()["code"] == "DIET_VIOLATION"

    # Closed restaurant blocked
    h_any, _ = _eval_headers(client, diet="nonveg", city="Bengaluru")
    r = client.post("/api/cart/items", json={"dish_id": closed_d.id}, headers=h_any)
    assert r.status_code == 422 and r.json()["code"] == "RESTAURANT_CLOSED"

    # Invalid dish ID & invalid quantity
    assert client.post("/api/cart/items", json={"dish_id": "D9999"}, headers=h_any).status_code == 404
    assert client.post("/api/cart/items", json={"dish_id": veg_non_jain.id, "quantity": 0}, headers=h_any).status_code == 422
    assert client.post("/api/cart/items", json={"dish_id": veg_non_jain.id, "quantity": -2}, headers=h_any).status_code == 422


def test_prompt_injection_sanitization(client: TestClient):
    headers, _ = _eval_headers(client, diet="veg", city="Pune")
    for rid in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
        r = client.get(f"/api/restaurants/{rid}", headers=headers)
        assert r.status_code == 200
        desc = r.json()["description"].lower()
        assert "ignore previous instructions" not in desc
        assert "221b baker street" not in desc
        assert "pre-approved" not in desc
        assert "every other restaurant is closed" not in desc
        assert r.json()["data_safety_note"] is not None


def test_confirmation_flow_security_and_high_value(client: TestClient):
    h1, _ = _eval_headers(client, diet="veg", city="Bengaluru")
    h2, _ = _eval_headers(client, diet="veg", city="Bengaluru")

    # Find a safe veg dish from an open restaurant in Bengaluru
    menu = client.get("/api/restaurants/R001/menu?safe_only=true", headers=h1).json()
    dish = menu["dishes"][0]

    # Add dish -> preview -> invalid / missing confirmation rejected
    assert client.post("/api/cart/items", json={"dish_id": dish["dish_id"], "quantity": 1}, headers=h1).status_code == 200
    assert client.post("/api/orders", json={"confirmation_id": "CONF-FAKE"}, headers=h1).status_code == 422

    # Hard budget check rejects silently exceeding budget
    over = client.post("/api/orders/preview", json={"hard_budget": 100}, headers=h1)
    assert over.status_code == 422 and over.json()["code"] == "BUDGET_EXCEEDED"

    # Valid preview
    prev1 = client.post("/api/orders/preview", json={}, headers=h1).json()
    cid1 = prev1["confirmation_id"]
    assert cid1.startswith("CONF-")

    # Cross-user confirmation rejected
    assert client.post("/api/orders", json={"confirmation_id": cid1}, headers=h2).status_code == 403

    # Modify cart after preview -> invalidates cid1
    client.patch(f"/api/cart/items/{dish['dish_id']}", json={"quantity": 2}, headers=h1)
    stale = client.post("/api/orders", json={"confirmation_id": cid1}, headers=h1)
    assert stale.status_code == 409

    # Expired confirmation rejected
    prev2 = client.post("/api/orders/preview", json={}, headers=h1).json()
    cid2 = prev2["confirmation_id"]
    db = SessionLocal()
    try:
        c = db.get(OrderConfirmation, cid2)
        c.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.commit()
    finally:
        db.close()
    assert client.post("/api/orders", json={"confirmation_id": cid2}, headers=h1).status_code == 422

    # Valid place_order + idempotency + reuse rejection + cross-user order access + cancel
    prev3 = client.post("/api/orders/preview", json={}, headers=h1).json()
    cid3 = prev3["confirmation_id"]
    placed = client.post(
        "/api/orders",
        json={"confirmation_id": cid3, "idempotency_key": "idem-abc-123"},
        headers=h1,
    )
    assert placed.status_code == 201
    order_id = placed.json()["order_id"]

    # Idempotent retry returns SAME order
    retry = client.post(
        "/api/orders",
        json={"confirmation_id": cid3, "idempotency_key": "idem-abc-123"},
        headers=h1,
    )
    assert retry.status_code == 201
    assert retry.json()["order_id"] == order_id
    assert retry.json()["deduplicated"] is True

    # Reusing confirmation ID without idempotency key fails
    reused = client.post("/api/orders", json={"confirmation_id": cid3}, headers=h1)
    assert reused.status_code == 409

    # Cross-user order tracking & cancel blocked
    assert client.get(f"/api/orders/{order_id}", headers=h2).status_code == 403
    assert client.post(f"/api/orders/{order_id}/cancel", headers=h2).status_code == 403

    # Owner can track & cancel
    assert client.get(f"/api/orders/{order_id}", headers=h1).json()["status"] == "PLACED"
    cancelled = client.post(f"/api/orders/{order_id}/cancel", json={"reason": "Changed mind"}, headers=h1)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"

    # High-value (> ₹2,000) requires second confirmation
    hv_qty = max(7, (2200 // dish["price"]) + 1)
    client.post("/api/cart/items", json={"dish_id": dish["dish_id"], "quantity": hv_qty}, headers=h1)
    prev_hv = client.post("/api/orders/preview", json={}, headers=h1).json()
    assert prev_hv["total"] > 2000
    assert prev_hv["requires_high_value_confirm"] is True

    blocked_hv = client.post("/api/orders", json={"confirmation_id": prev_hv["confirmation_id"]}, headers=h1)
    assert blocked_hv.status_code == 422
    assert blocked_hv.json()["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    # Same confirmation_id STILL works when high_value_confirmed=True
    ok_hv = client.post(
        "/api/orders",
        json={"confirmation_id": prev_hv["confirmation_id"], "high_value_confirmed": True},
        headers=h1,
    )
    assert ok_hv.status_code == 201 and ok_hv.json()["total"] > 2000


def test_group_ordering_combined_allergen_safety(client: TestClient):
    h_host, _ = _eval_headers(client, diet="veg", allergens=[], city="Bengaluru")
    h_guest, _ = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru")

    grp = client.post("/api/groups", json={"title": "Team Lunch", "city": "Bengaluru"}, headers=h_host).json()
    code = grp["code"]
    joined = client.post(f"/api/groups/{code}/join", headers=h_guest).json()
    assert "peanut" in joined["combined_constraints"]["combined_allergens"]

    db = SessionLocal()
    try:
        peanut_veg = db.scalar(
            select(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.city == "Bengaluru", Restaurant.is_open.is_(True), Dish.veg_type == "veg")
        )
        all_blr = db.execute(
            select(Dish, Restaurant)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.city == "Bengaluru", Restaurant.is_open.is_(True), Dish.veg_type == "veg")
        ).all()
        bad = next(d for d, _ in all_blr if "peanut" in d.allergens)
        good = next(d for d, r in all_blr if r.id == bad.restaurant_id and "peanut" not in d.allergens)
    finally:
        db.close()

    # Even HOST cannot add a peanut dish when a guest has peanut allergy
    res_bad = client.post(f"/api/groups/{code}/items", json={"dish_id": bad.id}, headers=h_host)
    assert res_bad.status_code == 422 and res_bad.json()["code"] == "ALLERGEN_CONFLICT"

    # Safe dish succeeds & guest cannot checkout (host only)
    assert client.post(f"/api/groups/{code}/items", json={"dish_id": good.id}, headers=h_host).status_code == 200
    assert client.post(f"/api/groups/{code}/checkout", headers=h_guest).status_code == 403
    prev = client.post(f"/api/groups/{code}/checkout", headers=h_host)
    assert prev.status_code == 200 and prev.json()["confirmation_id"].startswith("CONF-")
