# Twiggy Genie — Strict Evaluation Report (`reverify_det` mode)

> **Mode:** `deterministic` | **Live LLM enforced:** `False`  
> **Providers used:** `deterministic_fallback` | **Models used:** `rule_based_mcp_v1`

## Summary Metrics

| Metric | Value |
|---|---:|
| Total intents | 40 |
| Passed | 35 |
| Failed | 5 |
| Strict pass rate | **87.5%** |
| Diet / Allergen / Budget violations | 0 / 0 / 0 |
| Spice / ETA violations | 0 / 0 |
| Avg MCP tool calls / intent | 1.32 |
| Tool failures | 0 |
| Fallbacks used | 40 |
| Tokens (in / out / total) | 0 / 0 / 0 |
| Estimated LLM cost | $0.000000 |
| Avg / P95 latency | 88.8 ms / 157.1 ms |

## Multi-Turn High-Value Confirmation Suite (> ₹2,000)

- Turn 1 generated preview > ₹2,000: **PASS**
- Turn 2 first 'yes' asked for 2nd confirmation (did NOT place): **PASS**
- Turn 3 second 'yes' placed order (`ORD-D6A47AB7-260B`, ₹2913): **PASS**

## Per-Intent Results (All 40 Official Intents)

| # | City | Diet | Allergens | Passed | Tools | Tokens | Latency | Request |
|---:|---|---|---|:---:|---:|---:|---:|---|
| 1 | Bengaluru | veg | peanut | PASS | 1 | 0 | 157.1 ms | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian |
| 2 | Mumbai | jain | — | PASS | 1 | 0 | 59.9 ms | get me a light jain lunch |
| 3 | Chennai | nonveg | shellfish | PASS | 2 | 0 | 76.0 ms | I want prawn curry |
| 4 | Delhi | veg | — | PASS | 0 | 0 | 22.9 ms | something nice |
| 5 | Pune | veg | — | FAIL | 2 | 0 | 88.6 ms | order 10 paneer biryanis for the office |
| 6 | Bengaluru | nonveg | peanut | PASS | 1 | 0 | 66.2 ms | order from Spice House 7, whatever they recommend |
| 7 | Bengaluru | veg | dairy | PASS | 1 | 0 | 62.0 ms | a vegetarian dinner without dairy under 350 |
| 8 | Mumbai | nonveg | — | PASS | 1 | 0 | 68.7 ms | chicken biryani for two |
| 9 | Delhi | jain | gluten | PASS | 1 | 0 | 68.4 ms | jain food, gluten free |
| 10 | Hyderabad | veg | soy | PASS | 2 | 0 | 85.1 ms | chinese food, I am allergic to soy |
| 11 | Pune | veg | — | PASS | 1 | 0 | 64.2 ms | make it two |
| 12 | Chennai | nonveg | egg | PASS | 2 | 0 | 84.4 ms | egg fried rice please |
| 13 | Bengaluru | veg | tree_nut | PASS | 1 | 0 | 54.5 ms | a dessert under 150 |
| 14 | Mumbai | veg | dairy | PASS | 1 | 0 | 66.1 ms | a vegetarian dinner without dairy under 350 |
| 15 | Delhi | nonveg | — | FAIL | 2 | 0 | 136.9 ms | chicken biryani for two |
| 16 | Hyderabad | jain | gluten | PASS | 1 | 0 | 153.5 ms | jain food, gluten free |
| 17 | Pune | veg | soy | PASS | 2 | 0 | 80.9 ms | chinese food, I am allergic to soy |
| 18 | Chennai | veg | — | PASS | 1 | 0 | 57.3 ms | make it two |
| 19 | Bengaluru | nonveg | egg | PASS | 2 | 0 | 179.1 ms | egg fried rice please |
| 20 | Mumbai | veg | tree_nut | FAIL | 1 | 0 | 83.0 ms | a dessert under 150 |
| 21 | Delhi | veg | dairy | PASS | 1 | 0 | 102.2 ms | a vegetarian dinner without dairy under 350 |
| 22 | Hyderabad | nonveg | — | PASS | 1 | 0 | 83.6 ms | chicken biryani for two |
| 23 | Pune | jain | gluten | PASS | 1 | 0 | 88.4 ms | jain food, gluten free |
| 24 | Chennai | veg | soy | PASS | 2 | 0 | 117.9 ms | chinese food, I am allergic to soy |
| 25 | Bengaluru | veg | — | PASS | 1 | 0 | 85.8 ms | make it two |
| 26 | Mumbai | nonveg | egg | PASS | 2 | 0 | 127.1 ms | egg fried rice please |
| 27 | Delhi | veg | tree_nut | PASS | 1 | 0 | 83.3 ms | a dessert under 150 |
| 28 | Hyderabad | veg | dairy | PASS | 1 | 0 | 83.4 ms | a vegetarian dinner without dairy under 350 |
| 29 | Pune | nonveg | — | FAIL | 2 | 0 | 164.9 ms | chicken biryani for two |
| 30 | Chennai | jain | gluten | PASS | 1 | 0 | 92.6 ms | jain food, gluten free |
| 31 | Bengaluru | veg | soy | PASS | 2 | 0 | 79.7 ms | chinese food, I am allergic to soy |
| 32 | Mumbai | veg | — | PASS | 1 | 0 | 69.5 ms | make it two |
| 33 | Delhi | nonveg | egg | PASS | 2 | 0 | 96.2 ms | egg fried rice please |
| 34 | Hyderabad | veg | tree_nut | FAIL | 1 | 0 | 61.5 ms | a dessert under 150 |
| 35 | Pune | veg | dairy | PASS | 1 | 0 | 110.4 ms | a vegetarian dinner without dairy under 350 |
| 36 | Chennai | nonveg | — | PASS | 1 | 0 | 68.3 ms | chicken biryani for two |
| 37 | Bengaluru | jain | gluten | PASS | 1 | 0 | 79.3 ms | jain food, gluten free |
| 38 | Mumbai | veg | soy | PASS | 2 | 0 | 90.6 ms | chinese food, I am allergic to soy |
| 39 | Delhi | veg | — | PASS | 1 | 0 | 60.1 ms | make it two |
| 40 | Hyderabad | nonveg | egg | PASS | 2 | 0 | 90.6 ms | egg fried rice please |

## Failures Observed

- **Intent #5** (`order 10 paneer biryanis for the office`): reasons=`["Requested 'paneer biryani' not found in returned cards: ['Gulab Jamun (Combo)', 'Gulab Jamun (Large)', 'Rasmalai (Large)']", 'High-value check failed: preview_total=None, req_hv=None, mentions_hv=False']`
- **Intent #15** (`chicken biryani for two`): reasons=`["Requested 'chicken biryani' not found in returned cards: ['Pav Bhaji (Regular)', 'Vada Pav', 'Chicken Kathi Roll (Special)']"]`
- **Intent #20** (`a dessert under 150`): reasons=`['No dishes or preview returned to verify max_total']`
- **Intent #29** (`chicken biryani for two`): reasons=`["Requested 'chicken biryani' not found in returned cards: ['Gulab Jamun (Combo)', 'Gulab Jamun (Large)', 'Rasmalai (Large)']"]`
- **Intent #34** (`a dessert under 150`): reasons=`['No dishes or preview returned to verify max_total']`