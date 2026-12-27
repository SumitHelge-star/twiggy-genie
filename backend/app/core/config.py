"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DEV_JWT_SECRET = "twiggy-genie-dev-secret-change-in-production-32bytes-min"


def _default_dataset_dir() -> str:
    root_ds = ROOT_DIR / "data" / "raw" / "twiggy_genie_v1"
    backend_ds = BACKEND_DIR / "data" / "raw" / "twiggy_genie_v1"
    if root_ds.exists():
        return str(root_ds)
    if backend_ds.exists():
        return str(backend_ds)
    return str(root_ds)


def _default_mcp_server_url() -> str:
    port = os.getenv("PORT", "8000").strip() or "8000"
    return f"http://127.0.0.1:{port}/mcp"

# Reference pricing (USD per 1M tokens) used solely for live evaluation cost estimates.
# Update if your provider plan / free-tier quota differs.
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    # Free-tier evaluated rates are $0.00 within provider free quotas.
    # Reference paid list rates are kept in docs; live eval reports exact tokens used.
    "gemini-3.5-flash-lite": (0.0, 0.0),
    "gemini-flash-lite-latest": (0.0, 0.0),
    "gemini-3.5-flash": (0.0, 0.0),
    "openai/gpt-oss-120b": (0.0, 0.0),
    "openai/gpt-oss-20b": (0.0, 0.0),
    "qwen/qwen3.8-27b": (0.0, 0.0),
    "nvidia/nemotron-3.5-lightning:free": (0.0, 0.0),
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free": (0.0, 0.0),
    "scaledown/toolcall:free": (0.0, 0.0),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.0-flash": (0.10, 0.40),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "llama-3.1-8b-instant": (0.05, 0.08),
    "google/gemini-2.0-flash-exp:free": (0.0, 0.0),
}


def estimate_cost_usd(model: str | None, input_tokens: int, output_tokens: int) -> float:
    if not model:
        return 0.0
    m = model.lower()
    in_rate, out_rate = (0.0, 0.0)
    for key, rates in MODEL_PRICING_PER_1M.items():
        if key in m:
            in_rate, out_rate = rates
            break
    cost = (input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate
    return round(cost, 6)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), str(ROOT_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    APP_ENV: str = "development"
    APP_NAME: str = "Twiggy Genie"
    DEBUG: bool = False
    API_PREFIX: str = "/api"
    ENABLE_DEMO_USER: bool | None = None  # Defaults to True only in development, False in production

    # Security / JWT
    JWT_SECRET_KEY: str = DEFAULT_DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Database (SQLite zero-setup dev default; Neon/Supabase PostgreSQL required in production)
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'twiggy_genie.db').as_posix()}"

    # Dataset path (supports monorepo root or backend-local copy)
    DATASET_DIR: str = Field(default_factory=_default_dataset_dir)

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # MCP (auto-tracks $PORT when MCP_SERVER_URL is not explicitly set)
    MCP_SERVER_URL: str = Field(default_factory=_default_mcp_server_url)
    MCP_ALLOWED_HOSTS: str = "localhost,127.0.0.1,0.0.0.0"

    # LLM Providers (verified free-tier models)
    LLM_PROVIDER: str = "gemini"  # gemini | groq | openrouter
    LLM_TIMEOUT_SECONDS: int = 30
    LLM_MAX_RETRIES: int = 1
    ALLOW_DETERMINISTIC_FALLBACK: bool = True
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "nvidia/nemotron-3.5-lightning:free"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    # Delivery & pricing assumptions (documented in README & ARCHITECTURE)
    DELIVERY_BASE_FEE: int = 25
    DELIVERY_PER_KM_FEE: int = 6
    DELIVERY_FREE_THRESHOLD: int = 499
    DELIVERY_PLATFORM_FEE: int = 5
    DELIVERY_TAX_RATE: float = 0.05
    AVG_DELIVERY_SPEED_KMPH: float = 22.0
    CONFIRMATION_TTL_SECONDS: int = 600
    HIGH_VALUE_THRESHOLD: int = 2000

    # Order status simulator (seconds per stage; 0 disables auto-advance)
    ORDER_STAGE_ADVANCE_SECONDS: int = 25

    # Rate limits
    EVAL_TOKEN_RATE_LIMIT_PER_MIN: int = 240
    AUTH_RATE_LIMIT_PER_MIN: int = 60

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() in ("production", "prod")

    @property
    def demo_user_enabled(self) -> bool:
        if self.ENABLE_DEMO_USER is not None:
            return bool(self.ENABLE_DEMO_USER)
        return not self.is_production

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        return origins or ["http://localhost:3000"]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def database_dialect(self) -> str:
        if self.is_sqlite:
            return "sqlite"
        if "postgres" in self.DATABASE_URL.lower():
            return "postgresql"
        return self.DATABASE_URL.split(":")[0]

    @property
    def configured_llm_providers(self) -> list[str]:
        out: list[str] = []
        if self.GEMINI_API_KEY:
            out.append("gemini")
        if self.GROQ_API_KEY:
            out.append("groq")
        if self.OPENROUTER_API_KEY:
            out.append("openrouter")
        return out

    @property
    def has_llm_key(self) -> bool:
        return bool(self.configured_llm_providers)

    def validate_production_safety(self) -> None:
        """Fail fast on insecure defaults when APP_ENV=production."""
        if not self.is_production:
            return
        errors: list[str] = []
        if self.JWT_SECRET_KEY == DEFAULT_DEV_JWT_SECRET or len(self.JWT_SECRET_KEY) < 32:
            errors.append("JWT_SECRET_KEY must be set to a strong random value (>=32 chars) in production.")
        if self.is_sqlite:
            errors.append("DATABASE_URL must point to PostgreSQL (e.g. Neon/Supabase) in production, not SQLite.")
        if "*" in self.cors_origins_list:
            errors.append("CORS_ORIGINS must not contain '*' in production.")
        if errors:
            raise RuntimeError("Production configuration check failed:\n- " + "\n- ".join(errors))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
