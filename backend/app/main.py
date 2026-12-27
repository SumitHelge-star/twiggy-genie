"""Twiggy Genie FastAPI + Remote MCP Server entrypoint.

Exposes:
  - REST API:  /api/...
  - MCP Server (Streamable HTTP, Bearer Auth): /mcp
  - Health checks: /health, /api/health
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api import auth, cart, chat, eval_auth, groups, orders, restaurants, users
from app.core.config import settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.database.seed import seed_database
from app.database.session import SessionLocal, init_db
from app.mcp_server.server import get_mcp_asgi_app, mcp, serialize_mcp_tool_names

configure_logging(settings.DEBUG)
logger = logging.getLogger(__name__)

# Lazily instantiate MCP Streamable HTTP app BEFORE accessing session_manager
mcp_asgi_app = get_mcp_asgi_app()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_production_safety()
    logger.info("Starting %s (%s, db=%s)...", settings.APP_NAME, settings.APP_ENV, settings.database_dialect)
    init_db()
    # Auto-seed idempotently only if catalog is empty (zero cost on warm restarts)
    db = SessionLocal()
    try:
        count = db.execute(text("SELECT COUNT(*) FROM restaurants")).scalar() or 0
        if count == 0:
            logger.info("Database catalog empty — seeding official Twiggy Genie v1 dataset...")
            seed_database(db, create_demo_user=settings.demo_user_enabled)
    finally:
        db.close()

    async with mcp.session_manager.run():
        logger.info("Remote MCP Server mounted at /mcp with tools: %s", serialize_mcp_tool_names())
        yield
    logger.info("Shutting down %s.", settings.APP_NAME)


api_app = FastAPI(
    title="Twiggy Genie API",
    version="1.0.0",
    description=(
        "AI-powered food ordering platform for AccioJob India AI Open (AI Engineer – Build). "
        "Shares one commerce & guardrail service layer between REST (/api/*) and the remote MCP server (/mcp)."
    ),
    lifespan=lifespan,
)

# Restricted CORS configured from environment
api_app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)


# Global exception handlers
@api_app.exception_handler(AppError)
async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


@api_app.exception_handler(Exception)
async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"error": True, "code": "INTERNAL_ERROR", "message": "An unexpected server error occurred."},
    )


# Health endpoints
@api_app.get("/health", tags=["Health"])
@api_app.get("/api/health", tags=["Health"])
def health_check():
    db_ok = True
    restaurants_count = 0
    dishes_count = 0
    try:
        db = SessionLocal()
        try:
            restaurants_count = db.execute(text("SELECT COUNT(*) FROM restaurants")).scalar() or 0
            dishes_count = db.execute(text("SELECT COUNT(*) FROM dishes")).scalar() or 0
        finally:
            db.close()
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "env": settings.APP_ENV,
        "database": "connected" if db_ok else "error",
        "database_dialect": settings.database_dialect,
        "demo_user_enabled": settings.demo_user_enabled,
        "restaurants": restaurants_count,
        "dishes": dishes_count,
        "mcp_endpoint": "/mcp",
        "mcp_tools": serialize_mcp_tool_names(),
        "llm_configured": settings.has_llm_key,
        "configured_llm_providers": settings.configured_llm_providers,
        "llm_provider": settings.LLM_PROVIDER if settings.has_llm_key else "none",
    }


@api_app.get("/", tags=["Health"])
def root():
    return {
        "name": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
        "api_prefix": settings.API_PREFIX,
        "mcp_endpoint": "/mcp",
        "eval_token_endpoint": "/api/eval/token",
    }


# Register REST routers under /api
prefix = settings.API_PREFIX.rstrip("/")
api_app.include_router(auth.router, prefix=prefix)
api_app.include_router(eval_auth.router, prefix=prefix)
api_app.include_router(users.router, prefix=prefix)
api_app.include_router(restaurants.router, prefix=prefix)
api_app.include_router(cart.router, prefix=prefix)
api_app.include_router(orders.router, prefix=prefix)
api_app.include_router(chat.router, prefix=prefix)
api_app.include_router(groups.router, prefix=prefix)


class CombinedASGIRouter:
    """Route `/mcp` and `/mcp/` directly to FastMCP (no 307 redirects!), everything else to FastAPI.

    Forwards `lifespan` scope to FastAPI so `mcp.session_manager.run()` manages cleanup cleanly.
    """

    def __init__(self, fastapi_app: FastAPI, mcp_app: ASGIApp) -> None:
        self.fastapi_app = fastapi_app
        self.mcp_app = mcp_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("path") in ("/mcp", "/mcp/"):
            # Normalize trailing slash without issuing a redirect
            if scope.get("path") == "/mcp/":
                scope = dict(scope)
                scope["path"] = "/mcp"
            # Add CORS headers for browser-based MCP Inspector
            origin = dict(scope.get("headers") or []).get(b"origin", b"").decode("latin-1")
            if scope.get("method") == "OPTIONS":
                headers = [
                    (b"access-control-allow-origin", origin.encode("latin-1") if origin else b"*"),
                    (b"access-control-allow-methods", b"GET, POST, DELETE, OPTIONS"),
                    (b"access-control-allow-headers", b"Authorization, Content-Type, Accept, Mcp-Session-Id, Last-Event-ID"),
                    (b"access-control-expose-headers", b"Mcp-Session-Id"),
                ]
                await send({"type": "http.response.start", "status": 204, "headers": headers})
                await send({"type": "http.response.body", "body": b""})
                return

            async def send_with_cors(message):
                if message["type"] == "http.response.start" and origin:
                    hdrs = list(message.get("headers") or [])
                    hdrs.append((b"access-control-allow-origin", origin.encode("latin-1")))
                    hdrs.append((b"access-control-expose-headers", b"Mcp-Session-Id"))
                    message = {**message, "headers": hdrs}
                await send(message)

            await self.mcp_app(scope, receive, send_with_cors)
            return

        await self.fastapi_app(scope, receive, send)


app = CombinedASGIRouter(api_app, mcp_asgi_app)
