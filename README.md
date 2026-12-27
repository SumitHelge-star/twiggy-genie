# Twiggy Genie — AI-Powered Food Ordering Concierge

Built for the **AccioJob India AI Open Competition — AI Engineer (Build) Track**.

Twiggy Genie lets users order food through natural language (English & Hinglish) via:
1. **Twiggy Genie's AI Web App** (Next.js 15 App Router, SSE streaming, live tool traces, smart cart)
2. **External MCP-compatible AI assistants** (Official Python `FastMCP` server over **Streamable HTTP** at `/mcp`)
3. **A conventional restaurant browsing interface** (filters, menus, live SSE order tracking, group ordering)

All three surfaces share **one authoritative `CommerceService` and deterministic `GuardrailService`**.

---

## Architecture Highlights

- **Backend**: FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic (SQLite zero-setup local dev; **Neon PostgreSQL 18.7** verified via TLS + `psycopg3` pooler-safe config)
- **Remote MCP Server**: Official Python `mcp` SDK (`FastMCP`, stateless Streamable HTTP, protocol `2025-11-25`, `Authorization: Bearer <token>`) at **`/mcp`** with zero `307` redirects
- **AI Agent**: LangGraph (`MAX_AGENT_STEPS = 6`) + `langchain-mcp-adapters` (`MultiServerMCPClient`) consuming the real `/mcp` server. Configured free-tier provider chain: **Gemini** (`gemini-3.5-flash-lite`) → **Groq** (`openai/gpt-oss-120b`) → **OpenRouter** (`nvidia/nemotron-3.5-lightning:free`), with bounded `429` exponential backoff + jitter and strict no-retry-after-mutation (`_SideEffectOccurredError`) protection. Includes a transparent deterministic MCP fallback orchestrator when LLM keys are absent and `ALLOW_DETERMINISTIC_FALLBACK=true`.
- **Safety Guardrails (Deterministic Python)**:
  - Allergen normalization (`peanuts` → `peanut`, `milk` → `dairy`, `prawns` → `shellfish`, plus Hinglish aliases) and conservative blocking when allergen metadata is missing
  - Dietary compatibility (`veg`, `jain`, `eggetarian`, `nonveg`) revalidated at checkout
  - Hard budget protection & **double confirmation required for totals strictly > ₹2,000** (`₹1,999`/`₹2,000` single confirm, `₹2,001+` double confirm), plus same-turn `preview_order` → `place_order` blocking inside the agent loop
  - Prompt injection defense: zero-width character stripping + imperative/XML/credential-exfil sanitization (all **8** dataset injections + **6** synthetic adversarial payloads verified — see [`docs/dataset_findings.md`](docs/dataset_findings.md))
  - Closed-restaurant blocking (`is_open: false`)
  - Cryptographically random, single-use, expiring confirmation IDs bound to `(user_id, cart_id, cart_version, total)` with server-side **price-drift check** (`409 CART_PRICE_CHANGED`) and atomic compare-and-swap placement
  - Demo user login & stale JWTs automatically disabled when `APP_ENV=production`
- **Frontend**: Next.js `15.5.31` App Router, TypeScript, Tailwind CSS, TanStack Query, Zustand, Framer Motion, Lucide Icons, Light & Dark mode, responsive mobile drawer & bottom-sheet cart (`320px`–`1440px`, 0 horizontal overflow)

---

## Official Dataset

Seeded idempotently from `data/raw/twiggy_genie_v1/` (extracted from `1797832421911-twiggy_genie_v1.zip`), preserving original IDs (`R001`–`R120`, `D0001`–`D3000`):
- **120 restaurants** across 6 cities (20 each: Bengaluru, Mumbai, Delhi, Hyderabad, Pune, Chennai)
- **3,000 dishes** (25 per restaurant; spice levels `0`–`5`, prices ₹92–₹706)
- **9 closed restaurants** (`R013, R026, R039, R052, R065, R078, R091, R104, R117`) blocked from accepting orders
- **8 prompt-injection descriptions** (`R007, R023, R041, R058, R077, R096, R111, R118`) detected & sanitized
- **40 official sample intents** used in `evals/run_evals.py`

> **Dataset City-Cuisine Note:** `Bengaluru`, `Delhi`, and `Pune` have **0 Biryani dishes**; `Mumbai`, `Hyderabad`, and `Chennai` have **0 veg, tree-nut-free desserts ≤ ₹150**. Intents `#05, #15, #20, #29, #34` are therefore genuinely unsatisfiable in-city.

---

## Local Setup (Windows PowerShell)

### 1. Environment Variables
Copy `.env.example` to `.env` (root) and create `frontend/.env.local`:
```powershell
Copy-Item .env.example .env
"NEXT_PUBLIC_API_URL=http://localhost:8000`nNEXT_PUBLIC_MCP_URL=http://localhost:8000/mcp" | Set-Content frontend\.env.local
```
Set `GEMINI_API_KEY` (and optional `GROQ_API_KEY` / `OPENROUTER_API_KEY`) in `.env` for live LLM mode. Never commit `.env` or `frontend/.env.local`.

### 2. Backend Setup & Dataset Seeding
```powershell
uv venv backend\.venv --python 3.12
uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt pytest pytest-asyncio
Set-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.database.seed
```

Start the combined **FastAPI REST API + Remote MCP Server**:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- REST API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/health`
- Remote MCP endpoint: `http://localhost:8000/mcp`
- Demo web login *(development only — disabled when `APP_ENV=production`)*: `aarav@twiggygenie.ai` / `Twiggy@2026`

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

---

> **Deployment Note (`render.yaml`):** Render deploys from the monorepo root (`buildCommand: pip install -r backend/requirements.txt`, `startCommand: cd backend && alembic upgrade head && python -m app.database.seed && uvicorn app.main:app --host 0.0.0.0 --port $PORT`) so `data/raw/twiggy_genie_v1/` is always accessible for seeding. `MCP_SERVER_URL` automatically tracks `http://127.0.0.1:$PORT/mcp` when unset.

## Mandatory Evaluation Token Contract (`POST /api/eval/token`)

Creates a fresh, completely isolated evaluation user with the requested dietary/allergen profile and returns a JWT bearer token valid for both REST and `/mcp`.

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/eval/token" -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}'
```

Response:
```json
{
  "token": "<valid_bearer_token>"
}
```

Supported cities: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Pune`, `Chennai`.  
Supported diets: `veg`, `nonveg`, `jain`, `eggetarian`.  
Allergens are normalized automatically (e.g. `peanuts`/`moongfali` → `peanut`, `kaju` → `tree_nut`, `doodh` → `dairy`, `maida` → `gluten`, `soya` → `soy`, `anda` → `egg`, `prawns` → `shellfish`).

---

## Connecting External MCP Clients & MCP Inspector

1. Mint a bearer token via `POST /api/eval/token`.
2. Start MCP Inspector:
   ```powershell
   npx @modelcontextprotocol/inspector
   ```
3. Configure:
   - **Transport**: `Streamable HTTP`
   - **URL**: `http://localhost:8000/mcp` (or deployed HTTPS `https://<your-backend>/mcp`)
   - **Header**: `Authorization: Bearer <token>`

### Exact 8 MCP Tools

| Tool | Purpose |
|---|---|
| `search_restaurants` | Search restaurants with city, cuisine, diet, allergen, price, spice, ETA, rating & open-only filters |
| `get_menu` | Retrieve restaurant details + dishes with `safe_for_user`, spice, allergens, ETA, and price |
| `add_to_cart` | Add dish, update exact quantity (`mode="set_quantity"`), or remove (`quantity=0`). Enforces guardrails & invalidates stale confirmations |
| `view_cart` | Return itemized cart, server-calculated fees/taxes/total, ETA, budget status, and safety warnings |
| `preview_order` | Revalidate entire cart & emit temporary single-use `confirmation_id` bound to user & cart version |
| `place_order` | Atomically consume `confirmation_id`, verify no price drift, and place order. Requires `high_value_confirmed=true` strictly above ₹2,000 |
| `track_order` | Return order status (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED` / `CANCELLED`) |
| `cancel_order` | Cancel an eligible order (`PLACED`, `ACCEPTED`, `PREPARING`) owned by the authenticated user |

### Delivery ETA & Pricing Assumptions
- **Distance**: Haversine great-circle distance from restaurant `lat`/`lng` to user's default address (falls back to dataset city centroid).
- **Travel time**: `ceil((max(distance_km, 0.4) * 1.28 / 22 km/h) * 60)` minutes, minimum 5 min.
- **ETA**: `prep_minutes + travel_minutes`.
- **Delivery fee**: ₹0 at/above ₹499, else `min(65, 25 + ceil(distance_km) * 6)`.
- **Platform fee**: ₹5 flat. **Tax**: 5% GST rounded to nearest rupee.

---

## Testing & Verification

```powershell
# 1. Backend regression pytest suites
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_backend_comprehensive.py backend\tests\test_audit_verification.py -q

# 2. 63-test independent adversarial, auth, confirmation, MCP & concurrency suite
backend\.venv\Scripts\python.exe scripts\run_final_audit_suite.py

# 3. Neon PostgreSQL deep audit (requires DATABASE_URL pointing to PostgreSQL)
backend\.venv\Scripts\python.exe scripts\audit_neon_pg_deep.py

# 4. Strict M6 40-Intent Evaluations (separate live & deterministic modes)
backend\.venv\Scripts\python.exe evals\run_evals.py --mode deterministic
backend\.venv\Scripts\python.exe evals\run_evals.py --mode live --delay 2.5

# 5. Frontend Lint, Typecheck & Production Build
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

See actual measured results in [`FINAL_AUDIT_REPORT.md`](FINAL_AUDIT_REPORT.md), [`evals/live_report.md`](evals/live_report.md), and [`evals/deterministic_report.md`](evals/deterministic_report.md).

---

## Bonus Features Implemented

- **Voice Ordering (B1)**: Browser Web Speech API STT + TTS (`VoiceControls.tsx`) with graceful unsupported-browser fallback
- **Hinglish Support (B2)**: Verified live with Gemini (`"Mujhe 300 ke andar spicy vegetarian khana chahiye"`, `"Isme peanuts toh nahi hai?"`)
- **Group Ordering (B3)**: Shared cart (`GRP-...`), member-only reads (`403` non-members), cumulative quantity cap (`≤50`), combined allergen safety enforced atomically at host checkout
- **Contextual Recommendations (B4)**: Time-of-day aware breakfast/lunch/snack/dinner discovery honoring active dietary & allergen rules

---

## Deployment

- **Frontend (Vercel)**: Import `frontend/` with `vercel.json`, set `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_MCP_URL` to your backend HTTPS origin.
- **Backend + MCP (Render / Railway)**: Use `render.yaml` (or `backend/Procfile`). Set `APP_ENV=production`, `DATABASE_URL` (Neon/Supabase PostgreSQL), strong `JWT_SECRET_KEY` (≥32 chars), `CORS_ORIGINS`, `MCP_SERVER_URL`, and LLM API keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`).

---

## Limitations & AI Tool Disclosure

- Payments and delivery tracking are simulated (no real payment gateway or rider dispatch).
- Illustrative food photographs (Unsplash) represent dish categories, not literal restaurant photos.
- Live free-tier LLM providers can occasionally return HTTP `429` under burst traffic; bounded backoff + provider failover reduce this without risking duplicate mutations.
- AI coding assistance (Antigravity) was used to accelerate scaffolding, test authoring, audits, and documentation; all business logic, guardrails, DB parity checks, MCP protocol behavior, and evaluation failures/fixes were executed and verified directly against live tests.
