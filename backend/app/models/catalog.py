"""Restaurant and Dish ORM models (preserving official dataset IDs)."""
from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # R001..R120
    name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    cuisine: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    rating: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    open_hours: Mapped[str] = mapped_column(String(32), default="10:00-23:00", nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    price_band: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    is_flagged_injection: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    dishes: Mapped[list["Dish"]] = relationship(
        "Dish", back_populates="restaurant", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_restaurants_city_open_cuisine", "city", "is_open", "cuisine"),
    )


class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # D0001..D3000
    restaurant_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("restaurants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(180), index=True, nullable=False)
    veg_type: Mapped[str] = mapped_column(String(16), index=True, nullable=False)  # veg|egg|nonveg
    jain_friendly: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    spice_level: Mapped[int] = mapped_column(Integer, default=1, index=True, nullable=False)  # 0..5
    allergens: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    price: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    prep_minutes: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=4.0, nullable=False)
    image_key: Mapped[str] = mapped_column(String(64), default="default", nullable=False)

    restaurant: Mapped[Restaurant] = relationship("Restaurant", back_populates="dishes")

    __table_args__ = (
        Index("ix_dishes_restaurant_veg_price", "restaurant_id", "veg_type", "price"),
    )
