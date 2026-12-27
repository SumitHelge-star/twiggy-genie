"""Mandatory automated evaluation token endpoint: POST /api/eval/token."""
from __future__ import annotations

import secrets
import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, rate_limiter
from app.core.config import settings
from app.core.constants import CITY_CENTERS
from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.models.commerce import Cart
from app.models.user import Address, User
from app.schemas import EvalTokenRequest, EvalTokenResponse

router = APIRouter(prefix="/eval", tags=["Evaluation"])


@router.post("/token", response_model=EvalTokenResponse)
def create_eval_token(body: EvalTokenRequest, request: Request, db: Session = Depends(get_db)):
    """Create a fresh isolated evaluation user and return a bearer token valid for REST + MCP."""
    rate_limiter.check(f"eval:{get_client_ip(request)}", settings.EVAL_TOKEN_RATE_LIMIT_PER_MIN)

    suffix = uuid.uuid4().hex[:12]
    eval_user = User(
        email=f"eval-{suffix}@twiggy-eval.local",
        name=f"Eval User {suffix[:6]}",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role="eval",
        is_eval=True,
        city=body.city,
        diet=body.diet,
        allergens=body.allergens,
        default_budget=body.budget,
        is_onboarded=True,
    )
    db.add(eval_user)
    db.flush()

    lat, lng = CITY_CENTERS.get(body.city, CITY_CENTERS["Bengaluru"])
    db.add(
        Address(
            user_id=eval_user.id,
            label="Eval Default",
            line1=f"{body.city} Central Delivery Zone",
            city=body.city,
            lat=lat,
            lng=lng,
            is_default=True,
        )
    )
    db.add(Cart(user_id=eval_user.id, version=1))
    db.commit()

    token = create_access_token(
        eval_user.id,
        is_eval=True,
        extra_claims={"city": body.city, "diet": body.diet},
        expires_minutes=120,
    )
    return EvalTokenResponse(token=token)
