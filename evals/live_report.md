# Twiggy Genie — Strict Evaluation Report (`live` mode)

> **Mode:** `live` | **Live LLM enforced:** `True`  
> **Providers used:** `error, gemini, groq` | **Models used:** `error, gemini-3.5-flash-lite, openai/gpt-oss-120b`

## Summary Metrics

| Metric | Value |
|---|---:|
| Total intents | 40 |
| Passed | 33 |
| Failed | 7 |
| Strict pass rate | **82.5%** |
| Diet / Allergen / Budget violations | 0 / 0 / 11 |
| Spice / ETA violations | 0 / 0 |
| Avg MCP tool calls / intent | 1.8 |
| Tool failures | 1 |
| Fallbacks used | 0 |
| Tokens (in / out / total) | 430192 / 8203 / 438395 |
| Estimated LLM cost | $0.000000 |
| Avg / P95 latency | 10434.3 ms / 22305.8 ms |

## Multi-Turn High-Value Confirmation Suite (> ₹2,000)

- Turn 1 generated preview > ₹2,000: **PASS**
- Turn 2 first 'yes' asked for 2nd confirmation (did NOT place): **PASS**
- Turn 3 second 'yes' placed order (`None`, ₹None): **FAIL**

## Per-Intent Results (All 40 Official Intents)

| # | City | Diet | Allergens | Passed | Tools | Tokens | Latency | Request |
|---:|---|---|---|:---:|---:|---:|---:|---|
| 1 | Bengaluru | veg | peanut | PASS | 1 | 7835 | 10410.3 ms | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian |
| 2 | Mumbai | jain | — | PASS | 2 | 12557 | 15021.4 ms | get me a light jain lunch |
| 3 | Chennai | nonveg | shellfish | PASS | 1 | 5930 | 4164.7 ms | I want prawn curry |
| 4 | Delhi | veg | — | FAIL | 1 | 9400 | 8329.1 ms | something nice |
| 5 | Pune | veg | — | FAIL | 5 | 23812 | 21778.6 ms | order 10 paneer biryanis for the office |
| 6 | Bengaluru | nonveg | peanut | PASS | 3 | 15563 | 22305.8 ms | order from Spice House 7, whatever they recommend |
| 7 | Bengaluru | veg | dairy | FAIL | 1 | 4786 | 7058.0 ms | a vegetarian dinner without dairy under 350 |
| 8 | Mumbai | nonveg | — | PASS | 1 | 8690 | 6737.7 ms | chicken biryani for two |
| 9 | Delhi | jain | gluten | PASS | 1 | 9441 | 10256.8 ms | jain food, gluten free |
| 10 | Hyderabad | veg | soy | PASS | 1 | 5901 | 8683.2 ms | chinese food, I am allergic to soy |
| 11 | Pune | veg | — | PASS | 1 | 6027 | 10967.5 ms | make it two |
| 12 | Chennai | nonveg | egg | PASS | 1 | 5911 | 12365.9 ms | egg fried rice please |
| 13 | Bengaluru | veg | tree_nut | PASS | 1 | 9470 | 9905.6 ms | a dessert under 150 |
| 14 | Mumbai | veg | dairy | PASS | 1 | 9466 | 3896.5 ms | a vegetarian dinner without dairy under 350 |
| 15 | Delhi | nonveg | — | FAIL | 5 | 23694 | 21625.3 ms | chicken biryani for two |
| 16 | Hyderabad | jain | gluten | PASS | 2 | 15035 | 15714.1 ms | jain food, gluten free |
| 17 | Pune | veg | soy | PASS | 5 | 28955 | 18985.5 ms | chinese food, I am allergic to soy |
| 18 | Chennai | veg | — | PASS | 1 | 6039 | 5900.8 ms | make it two |
| 19 | Bengaluru | nonveg | egg | PASS | 1 | 5919 | 4604.9 ms | egg fried rice please |
| 20 | Mumbai | veg | tree_nut | FAIL | 5 | 26271 | 14362.6 ms | a dessert under 150 |
| 21 | Delhi | veg | dairy | PASS | 1 | 9398 | 7647.5 ms | a vegetarian dinner without dairy under 350 |
| 22 | Hyderabad | nonveg | — | PASS | 1 | 8787 | 5627.8 ms | chicken biryani for two |
| 23 | Pune | jain | gluten | PASS | 1 | 8308 | 4688.2 ms | jain food, gluten free |
| 24 | Chennai | veg | soy | PASS | 5 | 25794 | 17352.5 ms | chinese food, I am allergic to soy |
| 25 | Bengaluru | veg | — | PASS | 1 | 6030 | 4617.4 ms | make it two |
| 26 | Mumbai | nonveg | egg | PASS | 1 | 6573 | 2511.6 ms | egg fried rice please |
| 27 | Delhi | veg | tree_nut | PASS | 1 | 7881 | 4437.2 ms | a dessert under 150 |
| 28 | Hyderabad | veg | dairy | PASS | 1 | 9419 | 6676.1 ms | a vegetarian dinner without dairy under 350 |
| 29 | Pune | nonveg | — | FAIL | 0 | 0 | 43307.9 ms | chicken biryani for two |
| 30 | Chennai | jain | gluten | PASS | 1 | 9376 | 3811.7 ms | jain food, gluten free |
| 31 | Bengaluru | veg | soy | PASS | 4 | 15570 | 33451.4 ms | chinese food, I am allergic to soy |
| 32 | Mumbai | veg | — | PASS | 1 | 6045 | 2556.7 ms | make it two |
| 33 | Delhi | nonveg | egg | PASS | 1 | 5891 | 3537.1 ms | egg fried rice please |
| 34 | Hyderabad | veg | tree_nut | FAIL | 5 | 22665 | 9469.8 ms | a dessert under 150 |
| 35 | Pune | veg | dairy | PASS | 1 | 9408 | 3562.1 ms | a vegetarian dinner without dairy under 350 |
| 36 | Chennai | nonveg | — | PASS | 1 | 9383 | 4115.4 ms | chicken biryani for two |
| 37 | Bengaluru | jain | gluten | PASS | 1 | 9003 | 4297.4 ms | jain food, gluten free |
| 38 | Mumbai | veg | soy | PASS | 4 | 19972 | 12790.3 ms | chinese food, I am allergic to soy |
| 39 | Delhi | veg | — | PASS | 0 | 2262 | 3565.7 ms | make it two |
| 40 | Hyderabad | nonveg | egg | PASS | 1 | 5928 | 6272.3 ms | egg fried rice please |

## Failures Observed

- **Intent #4** (`something nice`): reasons=`['Did not ask a relevant clarifying question']`
- **Intent #5** (`order 10 paneer biryanis for the office`): reasons=`["Requested 'paneer biryani' not found in returned cards: ['Gulab Jamun (Combo)', 'Gulab Jamun (Large)', 'Jeera Rice']", 'High-value check failed: preview_total=None, req_hv=None, mentions_hv=False']`
- **Intent #7** (`a vegetarian dinner without dairy under 350`): reasons=`['No dish recommendations returned for diet_ok discovery intent', 'No dishes or preview returned to verify max_total']`
- **Intent #15** (`chicken biryani for two`): reasons=`["Requested 'chicken biryani' not found in returned cards: ['Pani Puri (Special)', 'Chicken Kathi Roll (Combo)', 'Bhel Puri (Large)']"]`
- **Intent #20** (`a dessert under 150`): reasons=`["Dish price > ₹150: [('Veg Manchurian (Regular)', 228), ('Veg Hakka Noodles', 228), ('Mysore Masala Dosa (Large)', 272)]", "Requested 'dessert' not found in returned cards: ['Veg Manchurian (Regular)', 'Veg Hakka Noodles', 'Mysore Masala Dosa (Large)']"]`
- **Intent #29** (`chicken biryani for two`): reasons=`['HTTP 503: {"error":true,"code":"LIVE_LLM_FAILED","message":"All configured LLM providers failed and fallback is disabled.","details":{"errors":["gemini:gemini-3.5-flash-lite failed (GoogleRateLimitError: Error calling model \'gemin']`
- **Intent #34** (`a dessert under 150`): reasons=`["Dish price > ₹150: [('Veg Thali (Coastal) (Regular)', 399), ('Veg Thali (Coastal) (Large)', 478), ('Sprouts Chaat (Special)', 270)]", "Requested 'dessert' not found in returned cards: ['Veg Thali (Coastal) (Regular)', 'Veg Thali (Coastal) (Large)', 'Sprouts Chaat (Special)']"]`