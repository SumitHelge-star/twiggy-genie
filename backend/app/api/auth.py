"""Authentication REST endpoints (register, login, logout, current user)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_client_ip, get_current_user, rate_limiter
from app.core.config import settings
from app.core.constants import CITY_CENTERS
from app.core.errors import AuthError, ConflictError
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.commerce import Cart
from app.models.user import Address, User
from app.schemas import AuthResponse, LoginRequest, RegisterRequest, UserResponse

DEMO_USER_EMAIL = "aarav@twiggygenie.ai"

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _load_user_full(db: Session, user_id: str) -> User:
    return db.scalar(select(User).options(selectinload(User.addresses)).where(User.id == user_id))  # type: ignore[return-value]


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(body: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check(f"auth:{get_client_ip(request)}", settings.AUTH_RATE_LIMIT_PER_MIN)
    email = body.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise ConflictError("EMAIL_EXISTS", "An account with this email already exists.")

    user = User(
        email=email,
        name=body.name.strip(),
        password_hash=hash_password(body.password),
        role="user",
        is_eval=False,
        city=body.city,
        diet=body.diet,
        allergens=body.allergens,
        default_budget=body.default_budget,
        is_onboarded=False,
    )
    db.add(user)
    db.flush()

    lat, lng = CITY_CENTERS.get(body.city, CITY_CENTERS["Bengaluru"])
    db.add(
        Address(
            user_id=user.id,
            label="Home",
            line1=f"{body.city} Central Delivery Zone",
            city=body.city,
            lat=lat,
            lng=lng,
            is_default=True,
        )
    )
    db.add(Cart(user_id=user.id, version=1))
    db.commit()

    full_user = _load_user_full(db, user.id)
    token = create_access_token(user.id, is_eval=False)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(full_user))


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check(f"auth:{get_client_ip(request)}", settings.AUTH_RATE_LIMIT_PER_MIN)
    email = body.email.lower().strip()
    if email == DEMO_USER_EMAIL and not settings.demo_user_enabled:
        raise AuthError("Demo account login is disabled in production.", code="DEMO_LOGIN_DISABLED")
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(body.password, user.password_hash):
        raise AuthError("Invalid email or password.", code="INVALID_CREDENTIALS")

    full_user = _load_user_full(db, user.id)
    token = create_access_token(user.id, is_eval=user.is_eval)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(full_user))


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)):
    # Stateless JWT logout; client clears token. Included for complete REST contract.
    return {"ok": True, "message": "Logged out successfully.", "user_id": current_user.id}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UserResponse.model_validate(_load_user_full(db, current_user.id))
