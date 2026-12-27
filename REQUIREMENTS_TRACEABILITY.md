# Requirements Traceability Matrix

Maps every AccioJob India AI Open (AI Engineer – Build) requirement to implementation files, executed tests, and verified post-audit status.

| ID | Category | Requirement | Implementation | Test / Verification | Status |
|---|---|---|---|---|---|
| D-1 | Dataset | Official 120 restaurants, 3,000 dishes, 6 cities preserved with original IDs | `data/raw/twiggy_genie_v1/`, `backend/app/database/seed.py` | `scripts/audit_neon_pg_deep.py` (0 mismatches, 0 orphans) | Verified (Neon PG + SQLite) |
| D-2 | Dataset | Idempotent seeding & relationship validation | `backend/app/database/seed.py` | `scripts/verify_neon_pg.py` (0 dupes on re-seed) + `pytest` | Verified |
| M1-1 | Auth | Register, login, logout, bcrypt password hashing, JWT; demo blocked in prod | `backend/app/api/auth.py`, `backend/app/api/deps.py`, `backend/app/core/security.py` | `scripts/run_final_audit_suite.py` (18 auth/authz checks) | Verified (fixed prod demo block) |
| M1-2 | Profile | Profile, addresses, diet (`veg`/`nonveg`/`jain`/`eggetarian`), allergens, budget | `backend/app/api/users.py`, `backend/app/models/user.py` | `scripts/run_final_audit_suite.py` + `pytest` | Verified |
| M1-3 | Eval Token | `POST /api/eval/token` creates isolated user & returns MCP-valid bearer token | `backend/app/api/eval_auth.py` | 6 cities, 4 diets, 7 allergen aliases, invalid payloads, live MCP | Verified |
| M2-1 | Commerce | Restaurants, menus, dish search with all filters & Haversine ETA calculation | `backend/app/services/commerce_service.py`, `backend/app/api/restaurants.py`, `backend/app/utils/geo.py` | `scripts/run_final_audit_suite.py` + `pytest` | Verified |
| M2-2 | Cart | Add, qty update, remove, clear, replace, server price calc, per-user isolation | `backend/app/services/commerce_service.py`, `backend/app/api/cart.py` | `scripts/run_final_audit_suite.py` (tampered price ignored) | Verified |
| M2-3 | Orders | Preview, atomic placement, price-drift check, idempotency, cancel, simulator, history | `backend/app/services/commerce_service.py`, `backend/app/api/orders.py` | Concurrent race test (1×201, 2×409) + Neon PG lifecycle | Verified |
| M3-1 | MCP | FastMCP Streamable HTTP at `/mcp` with Bearer auth, zero 307 redirects | `backend/app/mcp_server/server.py`, `backend/app/main.py` | `streamablehttp_client` (`2025-11-25`) + 5x concurrent clients | Verified |
| M3-2 | MCP | Exact 8 tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order` | `backend/app/mcp_server/server.py` | Typed schemas, unknown tool, missing arg, Neon PG end-to-end | Verified |
| M4-1 | Agent | LangGraph agent consuming real `/mcp` tools via `langchain-mcp-adapters` | `backend/app/agents/graph.py`, `backend/app/agents/llm.py` | Live Gemini (`gemini-3.5-flash-lite`) + Groq (`openai/gpt-oss-120b`) | Verified |
| M4-2 | Agent | Multi-turn memory, clarification, same-turn preview gate, no-retry after mutation | `backend/app/agents/graph.py`, `backend/app/agents/prompts.py` | `scripts/audit_live_multiturn.py` + unit partial-failure test | Verified |
| M5-1 | Guardrails | All 7 allergens, missing-allergen conservative block, diet drift, hard budget | `backend/app/guardrails/service.py` | `scripts/run_final_audit_suite.py` (0 violations across 40 live intents) | Verified |
| M5-2 | Guardrails | Prompt injection sanitization (8 official + 6 synthetic, zero-width & XML tags) | `backend/app/guardrails/sanitizer.py` | `scripts/run_final_audit_suite.py` + R007 browser check | Verified |
| M5-3 | Guardrails | Confirmation ID lifecycle, cart-version/price-drift binding, >₹2,000 double confirm | `backend/app/services/commerce_service.py`, `backend/app/agents/graph.py` | ₹1,999/₹2,000/₹2,001 boundary + live >₹2,000 multi-turn | Verified |
| M6-1 | Evals | Strict reproducible evaluator across 40 intents (separate live & deterministic reports) | `evals/run_evals.py`, `evals/live_report.md`, `evals/deterministic_report.md` | Live: 33/40 (82.5%); Det: 35/40 (87.5%); 0 diet/allergen violations | Verified |
| G-1 | Good-to-have | SSE streaming & collapsible tool execution traces | `backend/app/api/chat.py`, `frontend/src/components/chat/ToolTraceList.tsx` | Real Chrome audit + SSE bug fix | Verified |
| G-2 | Good-to-have | Persistent preference memory isolated per user | `backend/app/services/memory_service.py`, `frontend/src/app/preferences/page.tsx` | `scripts/run_final_audit_suite.py` | Verified |
| G-3 | Good-to-have | Live SSE order tracking with upfront authz & bounded reconnect | `backend/app/api/orders.py`, `frontend/src/app/orders/[id]/page.tsx` | Cross-user 403 check + Next.js build | Verified |
| B-1 | Bonus | Voice ordering (STT/TTS with graceful fallback) | `frontend/src/components/chat/VoiceControls.tsx` | Build + aria-labels check (mic untested headless) | Partial (headless env) |
| B-2 | Bonus | Hinglish understanding | `backend/app/agents/prompts.py`, `backend/app/agents/fallback_orchestrator.py` | Live `conv4_hinglish` (2/2 Gemini turns, 0 violations) | Verified |
| B-3 | Bonus | Group ordering with member-only reads, qty cap & combined allergen checkout | `backend/app/services/group_service.py`, `backend/app/api/groups.py`, `frontend/src/app/groups/` | `scripts/run_final_audit_suite.py` (fixed 3 bugs) | Verified |
| B-4 | Bonus | Contextual meal-time recommendations (safe per user profile) | `backend/app/api/restaurants.py`, `frontend/src/app/page.tsx` | `scripts/run_final_audit_suite.py` | Verified |
| FE-1 | Frontend | 3-column desktop + responsive mobile across 18 Next.js routes & 5 viewports | `frontend/src/app/` | `npm run typecheck && npm run build` + Chrome 320–1440px | Verified (0 overflow) |
| DEP-1 | Deploy | Production configs, Neon PG verified, docs accurate | `render.yaml`, `backend/Procfile`, `frontend/vercel.json`, `FINAL_AUDIT_REPORT.md` | Neon PG 13/13 deep audit (not yet deployed) | Ready (deploy pending) |
