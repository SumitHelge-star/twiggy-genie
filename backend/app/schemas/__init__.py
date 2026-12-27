"""Pydantic request/response schemas shared across REST APIs."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.constants import normalize_allergen_list, normalize_city, normalize_diet


# ---------- Auth & User ----------

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    city: str = "Bengaluru"
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int | None = Field(default=None, ge=50, le=50000)

    @field_validator("city")
    @classmethod
    def _val_city(cls, v: str) -> str:
        norm = normalize_city(v)
        if not norm:
            raise ValueError("City must be one of: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai")
        return norm

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: str) -> str:
        norm = normalize_diet(v)
        if not norm:
            raise ValueError("Diet must be one of: veg, nonveg, jain, eggetarian")
        return norm

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergen_list(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int | None = Field(default=None, ge=1, le=100000)

    @field_validator("city")
    @classmethod
    def _val_city(cls, v: str) -> str:
        norm = normalize_city(v)
        if not norm:
            raise ValueError("City must be one of: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai")
        return norm

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: str) -> str:
        norm = normalize_diet(v)
        if not norm:
            raise ValueError("Diet must be one of: veg, nonveg, jain, eggetarian")
        return norm

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergen_list(v)


class EvalTokenResponse(BaseModel):
    token: str


class AddressCreateRequest(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=60)
    line1: str = Field(min_length=3, max_length=255)
    city: str
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    is_default: bool = True

    @field_validator("city")
    @classmethod
    def _val_city(cls, v: str) -> str:
        norm = normalize_city(v)
        if not norm:
            raise ValueError("City must be one of: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai")
        return norm


class AddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    label: str
    line1: str
    city: str
    lat: float
    lng: float
    is_default: bool


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    city: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, ge=0, le=100000)
    spice_preference: int | None = Field(default=None, ge=0, le=5)
    preferred_cuisines: list[str] | None = None
    is_onboarded: bool | None = None

    @field_validator("city")
    @classmethod
    def _val_city(cls, v: str | None) -> str | None:
        if v is None:
            return None
        norm = normalize_city(v)
        if not norm:
            raise ValueError("City must be one of: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai")
        return norm

    @field_validator("diet")
    @classmethod
    def _val_diet(cls, v: str | None) -> str | None:
        if v is None:
            return None
        norm = normalize_diet(v)
        if not norm:
            raise ValueError("Diet must be one of: veg, nonveg, jain, eggetarian")
        return norm

    @field_validator("allergens")
    @classmethod
    def _val_allergens(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return normalize_allergen_list(v)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    name: str
    role: str
    is_eval: bool
    city: str
    diet: str
    allergens: list[str]
    default_budget: int | None
    spice_preference: int
    favourite_restaurant_ids: list[str]
    favourite_dish_ids: list[str]
    preferred_cuisines: list[str]
    remembered_preferences: dict[str, Any]
    is_onboarded: bool
    addresses: list[AddressResponse] = Field(default_factory=list)


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserResponse


# ---------- Cart & Orders ----------

class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=2, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    special_instructions: str = Field(default="", max_length=300)
    replace_restaurant: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class PreviewOrderRequest(BaseModel):
    address_id: str | None = None
    special_notes: str = Field(default="", max_length=400)
    hard_budget: int | None = Field(default=None, ge=1, le=100000)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=4, max_length=64)
    high_value_confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=96)


class CancelOrderRequest(BaseModel):
    reason: str = Field(default="", max_length=300)


# ---------- Chat ----------

class ChatSendRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New order chat", max_length=160)


# ---------- Groups ----------

class GroupCreateRequest(BaseModel):
    title: str = Field(default="Group Feast", min_length=2, max_length=120)
    city: str | None = None
    restaurant_id: str | None = None


class GroupAddItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)
