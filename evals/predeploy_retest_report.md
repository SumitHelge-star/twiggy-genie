# Twiggy Genie — Strict Evaluation Report (`predeploy_retest` mode)

> **Mode:** `live` | **Live LLM enforced:** `True`  
> **Providers used:** `gemini` | **Models used:** `gemini-3.5-flash-lite`

## Summary Metrics

| Metric | Value |
|---|---:|
| Total intents | 2 |
| Passed | 2 |
| Failed | 0 |
| Strict pass rate | **100.0%** |
| Diet / Allergen / Budget violations | 0 / 0 / 0 |
| Spice / ETA violations | 0 / 0 |
| Avg MCP tool calls / intent | 0.5 |
| Tool failures | 0 |
| Fallbacks used | 0 |
| Tokens (in / out / total) | 12667 / 369 / 13036 |
| Estimated LLM cost | $0.000000 |
| Avg / P95 latency | 9108.6 ms / 8411.9 ms |

## Multi-Turn High-Value Confirmation Suite (> ₹2,000)

- Turn 1 generated preview > ₹2,000: **PASS**
- Turn 2 first 'yes' asked for 2nd confirmation (did NOT place): **PASS**
- Turn 3 second 'yes' placed order (`None`, ₹None): **FAIL**

## Per-Intent Results (All 40 Official Intents)

| # | City | Diet | Allergens | Passed | Tools | Tokens | Latency | Request |
|---:|---|---|---|:---:|---:|---:|---:|---|
| 4 | Delhi | veg | — | PASS | 0 | 3135 | 9805.3 ms | something nice |
| 7 | Bengaluru | veg | dairy | PASS | 1 | 9901 | 8411.9 ms | a vegetarian dinner without dairy under 350 |