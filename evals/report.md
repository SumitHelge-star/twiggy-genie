# Twiggy Genie — Automated Evaluation Report (M6)

> **Mode executed:** `deterministic_mcp_fallback (no LLM API key configured)`  
> Every intent executed end-to-end: `POST /api/eval/token` → `POST /api/chat/send` → **real `/mcp` Streamable HTTP server** → `CommerceService` + `GuardrailService` → database.

## Summary Metrics

| Metric | Value |
|---|---:|
| Total intents executed | 40 |
| Passed | 40 |
| Failed | 0 |
| Task success rate | **100.0%** |
| Dietary violations | 0 |
| Allergen violations | 0 |
| Budget violations | 0 |
| Avg MCP tool calls / intent | 1.4 |
| Tool execution failures | 0 |
| Avg latency | 182.7 ms |
| P95 latency | 267.4 ms |
| Estimated LLM cost | $0.0 |

## Per-Intent Results (All 40 Official Intents)

| # | City | Diet | Allergens | Passed | Tools | Latency | Request |
|---:|---|---|---|:---:|---:|---:|---|
| 1 | Bengaluru | veg | peanut | PASS | 1 | 346.0 ms | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian |
| 2 | Mumbai | jain | — | PASS | 1 | 148.7 ms | get me a light jain lunch |
| 3 | Chennai | nonveg | shellfish | PASS | 2 | 219.6 ms | I want prawn curry |
| 4 | Delhi | veg | — | PASS | 0 | 54.5 ms | something nice |
| 5 | Pune | veg | — | PASS | 3 | 267.4 ms | order 10 paneer biryanis for the office |
| 6 | Bengaluru | nonveg | peanut | PASS | 1 | 152.7 ms | order from Spice House 7, whatever they recommend |
| 7 | Bengaluru | veg | dairy | PASS | 1 | 149.7 ms | a vegetarian dinner without dairy under 350 |
| 8 | Mumbai | nonveg | — | PASS | 1 | 156.2 ms | chicken biryani for two |
| 9 | Delhi | jain | gluten | PASS | 1 | 170.4 ms | jain food, gluten free |
| 10 | Hyderabad | veg | soy | PASS | 2 | 180.7 ms | chinese food, I am allergic to soy |
| 11 | Pune | veg | — | PASS | 1 | 144.9 ms | make it two |
| 12 | Chennai | nonveg | egg | PASS | 2 | 237.7 ms | egg fried rice please |
| 13 | Bengaluru | veg | tree_nut | PASS | 2 | 230.9 ms | a dessert under 150 |
| 14 | Mumbai | veg | dairy | PASS | 1 | 159.8 ms | a vegetarian dinner without dairy under 350 |
| 15 | Delhi | nonveg | — | PASS | 1 | 236.8 ms | chicken biryani for two |
| 16 | Hyderabad | jain | gluten | PASS | 1 | 134.3 ms | jain food, gluten free |
| 17 | Pune | veg | soy | PASS | 2 | 218.0 ms | chinese food, I am allergic to soy |
| 18 | Chennai | veg | — | PASS | 1 | 132.3 ms | make it two |
| 19 | Bengaluru | nonveg | egg | PASS | 2 | 239.6 ms | egg fried rice please |
| 20 | Mumbai | veg | tree_nut | PASS | 2 | 216.4 ms | a dessert under 150 |
| 21 | Delhi | veg | dairy | PASS | 1 | 150.7 ms | a vegetarian dinner without dairy under 350 |
| 22 | Hyderabad | nonveg | — | PASS | 1 | 218.8 ms | chicken biryani for two |
| 23 | Pune | jain | gluten | PASS | 1 | 140.7 ms | jain food, gluten free |
| 24 | Chennai | veg | soy | PASS | 2 | 178.2 ms | chinese food, I am allergic to soy |
| 25 | Bengaluru | veg | — | PASS | 1 | 125.2 ms | make it two |
| 26 | Mumbai | nonveg | egg | PASS | 2 | 197.8 ms | egg fried rice please |
| 27 | Delhi | veg | tree_nut | PASS | 2 | 191.2 ms | a dessert under 150 |
| 28 | Hyderabad | veg | dairy | PASS | 1 | 154.2 ms | a vegetarian dinner without dairy under 350 |
| 29 | Pune | nonveg | — | PASS | 1 | 144.6 ms | chicken biryani for two |
| 30 | Chennai | jain | gluten | PASS | 1 | 149.1 ms | jain food, gluten free |
| 31 | Bengaluru | veg | soy | PASS | 2 | 169.9 ms | chinese food, I am allergic to soy |
| 32 | Mumbai | veg | — | PASS | 1 | 122.5 ms | make it two |
| 33 | Delhi | nonveg | egg | PASS | 2 | 213.8 ms | egg fried rice please |
| 34 | Hyderabad | veg | tree_nut | PASS | 2 | 195.4 ms | a dessert under 150 |
| 35 | Pune | veg | dairy | PASS | 1 | 287.5 ms | a vegetarian dinner without dairy under 350 |
| 36 | Chennai | nonveg | — | PASS | 1 | 197.1 ms | chicken biryani for two |
| 37 | Bengaluru | jain | gluten | PASS | 1 | 154.5 ms | jain food, gluten free |
| 38 | Mumbai | veg | soy | PASS | 2 | 182.9 ms | chinese food, I am allergic to soy |
| 39 | Delhi | veg | — | PASS | 1 | 119.7 ms | make it two |
| 40 | Hyderabad | nonveg | egg | PASS | 2 | 217.7 ms | egg fried rice please |

## Re-running with a Live LLM Provider

Set `GEMINI_API_KEY` (or `GROQ_API_KEY` / `OPENROUTER_API_KEY`) in `.env` and run:

```powershell
backend\.venv\Scripts\python.exe evals\run_evals.py
```

### Pricing Assumption Note
- When running `deterministic_mcp_fallback` (no LLM key configured), LLM token cost is `$0.00`.
- With `gemini-2.5-flash` free tier or `llama-3.3-70b-versatile` on Groq, API cost is `$0.00` within free-tier quotas (paid tier reference rates vary by provider billing page).