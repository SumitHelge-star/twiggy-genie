"""User and Address ORM models."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)
    is_eval: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    city: Mapped[str] = mapped_column(String(64), default="Bengaluru", index=True, nullable=False)
    diet: Mapped[str] = mapped_column(String(24), default="veg", nullable=False)  # veg|nonveg|jain|eggetarian
    allergens: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    default_budget: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spice_preference: Mapped[int] = mapped_column(Integer, default=2, nullable=False)

    favourite_restaurant_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    favourite_dish_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_cuisines: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    remembered_preferences: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_onboarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    addresses: Mapped[list["Address"]] = relationship(
        "Address", back_populates="user", cascade="all, delete-orphan"
    )
    cart: Mapped["Cart | None"] = relationship(  # type: ignore[name-defined]
        "Cart", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Address(Base):
    __tablename__ = "addresses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    label: Mapped[str] = mapped_column(String(60), default="Home", nullable=False)
    line1: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped[User] = relationship("User", back_populates="addresses")
