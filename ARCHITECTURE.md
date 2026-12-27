# Twiggy Genie — System Architecture

## 1. High-Level System Architecture

```mermaid
flowchart LR
  User["User (Web / Mobile Browser)"]
  Ext["External MCP Client\n(Claude / Inspector / Judge Harness)"]

  subgraph FE["Genie AI Web App (Next.js 15.5.31 App Router)"]
    UI["3-Column Chat + Smart Cart\n18 Compiled Routes (320px-1440px)"]
  end

  subgraph BE["Unified FastAPI + FastMCP Server"]
    Router["CombinedASGIRouter\n/api/* -> FastAPI | /mcp -> FastMCP (0 redirects)"]
    REST["REST Routers\n(Auth, Eval Token, Catalog, Cart, Orders, Chat, Groups)"]
    MCP["FastMCP Server\nStreamable HTTP + Bearer Auth\n(Exact 8 Tools, Protocol 2025-11-25)"]
    Agent["LangGraph Agent (MAX_AGENT_STEPS=6)\nGemini -> Groq -> OpenRouter\n+ 429 Backoff + No-Retry After Mutation"]
    Guard["Central GuardrailService\n+ Prompt Injection Sanitizer"]
    Comm["Shared CommerceService\n& Order Status Simulator"]
  end

  DB[("Neon PostgreSQL 18.7 (Prod)\nor SQLite WAL (Local Dev)")]

  User --> UI
  UI -- "REST + SSE (bounded reconnect)" --> Router
  Ext -- "Streamable HTTP\nAuthorization: Bearer" --> Router
  Router --> REST
  Router --> MCP
  REST --> Agent
  Agent -- "Real MCP Protocol\n(/mcp + Bearer JWT)" --> MCP
  REST --> Comm
  MCP --> Comm
  Comm --> Guard
  Comm --> DB
```

## 2. Database ER Diagram (13 Tables, 21 FKs, 4 UQs, 45 Indexes)

```mermaid
erDiagram
  USERS ||--o{ ADDRESSES : has
  USERS ||--|| CARTS : owns
  USERS ||--o{ ORDERS : places
  USERS ||--o{ ORDER_CONFIRMATIONS : generates
  USERS ||--o{ CONVERSATIONS : owns
  CONVERSATIONS ||--o{ MESSAGES : contains
  RESTAURANTS ||--o{ DISHES : serves
  CARTS ||--o{ CART_ITEMS : contains
  DISHES ||--o{ CART_ITEMS : references
  ORDER_CONFIRMATIONS ||--o| ORDERS : consumed_by
  GROUP_ORDERS ||--o{ GROUP_MEMBERS : includes
  GROUP_ORDERS ||--o{ GROUP_ITEMS : contains
```

Managed via Alembic (`66ad943c3f36`, transactional DDL on PostgreSQL). Engine setup normalizes `postgres://`/`postgresql://` to `postgresql+psycopg://`, sets `prepare_threshold=None` for Neon/PgBouncer poolers, `pool_pre_ping=True`, and `pool_recycle=300`.

## 3. Secure Order Confirmation Sequence

```mermaid
sequenceDiagram
  participant U as User / Judge
  participant A as Agent / MCP Client
  participant M as FastMCP (/mcp)
  participant S as CommerceService + GuardrailService
  participant D as Database

  U->>A: "Order 2 spicy veg dishes under ₹300"
  A->>M: add_to_cart(dish_id, qty)
  M->>S: Enforce open restaurant + diet + allergens
  S->>D: Insert CartItem, cart.version++, invalidate stale confirmations
  A->>M: preview_order(hard_budget=300)
  M->>S: Revalidate all items + compute server bill + budget check
  S->>D: Create single-use CONF-... (TTL 10 min, bound to cart_version & total)
  M-->>A: Order preview + confirmation_id
  Note over A: Agent loop blocks same-turn place_order after preview
  A-->>U: Show summary & wait for EXPLICIT approval
  U->>A: "Yes, confirm" (2nd explicit turn if total > ₹2,000)
  A->>M: place_order(confirmation_id, high_value_confirmed)
  M->>S: Re-check live DB prices (CART_PRICE_CHANGED) + atomic CAS UPDATE is_consumed=true
  S->>D: Create Order (PLACED), clear cart, update preference memory
  M-->>A: Order confirmation (ORD-...)
```

## 4. Guardrail & Resilience Architecture

All safety enforcement lives in deterministic Python (`backend/app/guardrails/` and `backend/app/services/`):
1. **Allergen Normalization & Blocking** (`service.py`): Canonicalizes English & Hinglish aliases (`peanuts`/`moongfali` → `peanut`, `milk`/`doodh` → `dairy`, `prawns` → `shellfish`), treats `veg_type == 'egg'` as containing `egg`, treats missing (`None`) allergen metadata conservatively, and returns safe alternatives.
2. **Dietary Compatibility** (`service.py`): Enforces `jain`, `veg`, `eggetarian`, `nonveg` on search, cart, preview, and placement.
3. **Budget, Price-Drift & High-Value Gate** (`service.py` + `commerce_service.py` + `graph.py`): Rejects hard-budget overruns on `preview_order`, invalidates confirmations if DB menu prices drift (`409 CART_PRICE_CHANGED`), enforces exact `> ₹2,000` double confirmation (`₹1,999`/`₹2,000` single, `₹2,001+` double), and blocks same-turn `preview_order` → `place_order` inside the agent loop.
4. **Prompt Injection Defense** (`sanitizer.py`): Strips invisible zero-width Unicode characters, removes imperative/XML `<tool_call>`/credential-exfil directives (all 8 official dataset injections + 6 synthetic adversarial payloads verified).
5. **Authorization & Isolation** (`api/deps.py`, `api/auth.py`, `api/groups.py`, `api/chat.py`, `api/orders.py`, `mcp_server/server.py`): Server-derived JWT user identity only; demo login & stale JWTs blocked when `APP_ENV=production`; cross-user access rejected on conversations (`404`), group reads/checkouts (`403`), orders/SSE streams (`403`), carts, confirmations, addresses, and preference memory.
6. **LLM Rate-Limit & Mutation Safety** (`agents/graph.py`): Bounded exponential backoff with jitter (`MAX_RATE_LIMIT_RETRIES = 1`) for transient `429`/`503` failures before provider failover (`Gemini → Groq → OpenRouter`). If any mutating tool (`add_to_cart`, `place_order`, `cancel_order`) succeeded before failure, `_SideEffectOccurredError` halts all retries/failovers to prevent duplicate side effects.

## 5. Evaluation Architecture

`evals/run_evals.py` explicitly separates `--mode deterministic` from `--mode live` (`X-Require-Live-LLM: true`, zero silent fallback). Strict assertions check non-empty replies, live engine provenance, diet/allergen/spice/ETA/budget compliance, dish relevance, clarification relevance, prompt-injection resistance, and multi-turn `> ₹2,000` double confirmation.

## 6. Key Trade-offs & Scaling

- **Single FastAPI + FastMCP ASGI app**: Eliminates inter-service latency and fits free-tier Render/Railway limits while serving real Streamable HTTP `/mcp` with zero `307` redirects.
- **Stateless HTTP MCP (`stateless_http=True`)**: Avoids sticky-session failures across restarts or scaled workers.
- **SQLite dev / Neon PostgreSQL 18.7 prod**: Low local RAM usage with verified PostgreSQL ACID/migration parity.
- **SSE over WebSockets**: Simpler HTTPS proxy support and bounded auto-reconnect (`3` retries) for AI streaming and live order tracking.
