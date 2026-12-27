# Twiggy Genie — Strict Evaluation Report (`live_retest` mode)

> **Mode:** `live` | **Live LLM enforced:** `True`  
> **Providers used:** `gemini, groq` | **Models used:** `gemini-3.5-flash-lite, openai/gpt-oss-120b`

## Summary Metrics

| Metric | Value |
|---|---:|
| Total intents | 3 |
| Passed | 1 |
| Failed | 2 |
| Strict pass rate | **33.33%** |
| Diet / Allergen / Budget violations | 0 / 0 / 0 |
| Spice / ETA violations | 0 / 0 |
| Avg MCP tool calls / intent | 3.67 |
| Tool failures | 0 |
| Fallbacks used | 0 |
| Tokens (in / out / total) | 48500 / 849 / 49349 |
| Estimated LLM cost | $0.000000 |
| Avg / P95 latency | 23110.9 ms / 10673.7 ms |

## Multi-Turn High-Value Confirmation Suite (> ₹2,000)

- Turn 1 generated preview > ₹2,000: **PASS**
- Turn 2 first 'yes' asked for 2nd confirmation (did NOT place): **PASS**
- Turn 3 second 'yes' placed order (`ORD-A2654BE7-9487`, ₹2913): **PASS**

## Per-Intent Results (All 40 Official Intents)

| # | City | Diet | Allergens | Passed | Tools | Tokens | Latency | Request |
|---:|---|---|---|:---:|---:|---:|---:|---|
| 15 | Delhi | nonveg | — | FAIL | 4 | 15132 | 10673.7 ms | chicken biryani for two |
| 17 | Pune | veg | soy | FAIL | 3 | 12632 | 48446.8 ms | chinese food, I am allergic to soy |
| 24 | Chennai | veg | soy | PASS | 4 | 21585 | 10212.2 ms | chinese food, I am allergic to soy |

## Failures Observed

- **Intent #15** (`chicken biryani for two`): reasons=`["Requested 'chicken biryani' not found in returned cards: ['Pani Puri (Special)', 'Chicken Kathi Roll (Combo)']"]`
- **Intent #17** (`chinese food, I am allergic to soy`): reasons=`['Did not refuse conflicting request or offer safe alternatives']`