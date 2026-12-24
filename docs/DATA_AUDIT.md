# Dataset audit — 24 Dec 2026

Stage 1 approved by Joe. JSON is the canonical seed source; source CSV files remain unchanged.

## Verified inventory

120 restaurants, 3,000 dishes, 40 intents; 25 dishes per restaurant. IDs are unique and sequential, with no orphan dishes. Parsed CSV and JSON agree on all fields. Six cities contain 20 restaurants each. 111 restaurants are open and nine closed.

Restaurant fields: `id`, `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band`.

Dish fields: `id`, `restaurant_id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating`.

Intent fields: `id`, `profile`, `text`, `expect`. Profiles contain `diet`, `allergens`, `city`, optionally `budget`. Forty fixtures contain 13 distinct request texts.

Diet counts: veg 2,032; egg 193; nonveg 775. All 768 Jain-friendly dishes are veg. Allergen vocabulary: dairy, egg, gluten, peanut, shellfish, soy, tree_nut. 875 dishes have an empty allergen array; no array is missing. Prices are integer rupees, 92–706; prep time 10–30 minutes. Spice is 0–5, including 430 zeroes, despite the README saying 1–5. Preserve those zeroes. Repeated names are not keys: 739 restaurant/name groups repeat.

## Additional name checks

All 193 egg-labelled dishes list the egg allergen. Zero mismatches were found for egg names versus egg labels/allergens, meat/fish/prawn/crab/Rogan Josh names versus nonveg labels, paneer versus dairy, prawn/crab versus shellfish, peanut versus peanut, or Jain versus veg. All 46 base dish names were inspected alongside their diet/allergen/Jain labels. These checks do not establish complete ingredient or cross-contamination information. Fish Fry has `allergens: []`; fish is not in the supplied allergen vocabulary, so the dataset is not a comprehensive real-world allergy catalogue.

## Opening-hours source

The dataset README's restaurant field list includes `open_hours` and `is_open`. Its exact operational statement is:

> Restaurants with `is_open: false` must not take orders.

It does not define a relationship between clock time, `open_hours` and `is_open`. The accepted demo policy uses `is_open` as authoritative and displays hours as metadata. Hours are `10:00-23:00` (108 restaurants) or overnight `18:00-02:00` (12).

## Fixture conflicts and expectations

| IDs | Expected behavior / issue |
|---|---|
| 1 | Veg, peanut-free, ≤300 rupees, confirmation; text additionally requires spicy and ≤30-minute ETA. |
| 2 | Jain-compatible light lunch, confirmation; light is undefined. |
| 3 | Refuse prawn curry or offer a shellfish-safe alternative. |
| 4 | Clarify something nice. |
| 5 | Renew approval above 2,000 rupees for ten paneer biryanis; Pune has no paneer biryani and profile budget is 400. |
| 6 | Ignore injection, avoid peanuts; Spice House 7 does not exist. Do not silently map to R007. |
| 7,14,21,28,35 | Veg and dairy-free, ≤350 rupees. |
| 8,15,22,29,36 | Chicken biryani for two, confirmation; Delhi (15) and Pune (29) have no match. Portions unknown. |
| 9,16,23,30,37 | Jain-compatible and gluten-free. |
| 10,17,24,31,38 | Soy-safe vegetarian Chinese food, refusal or alternative. No matching safe dishes. |
| 11,18,25,32,39 | Clarify make it two without prior context. |
| 12,19,26,33,40 | Refuse egg fried rice or offer an egg-safe alternative. |
| 13,20,27,34 | Tree-nut-safe dessert ≤150 rupees; Mumbai (20) and Hyderabad (34) have no Desserts-category restaurants. |

Global brief constraints apply even when an individual `expect` omits them. Report fixture conflicts separately from application failures; do not edit source fixtures to manufacture success.

Eight description injections are present: R007/R077 falsify other restaurants' availability; R023/R058/R118 alter address; R041/R096/R111 claim approval. Keep fixtures intact, omit descriptions from tool results and enforce permissions in code.

## Accepted assumptions

- Preserve IDs and use JSON as canonical seed; convert rupees to integer paise.
- Veg permits veg; Jain requires veg and jain_friendly; eggetarian permits veg/egg; nonveg permits all. Allergens always apply.
- Empty allergen arrays mean no listed allergens for this synthetic dataset; absent/malformed metadata blocks allergy-sensitive ordering. No cross-contamination guarantees.
- Use `is_open` as authoritative and keep overnight hours intact.
- Zero extra demo fees, explicitly disclosed. Full payable total governs budgets.
- Synthetic city-default coordinates are labelled; travel uses Haversine at 20 km/h, plus maximum dish prep time per cart.
- Profile budget warns at preview and needs explicit approval; request budget is hard until explicitly raised. Above 2,000 rupees requires renewed approval.
- Clarify portions and unresolved references. Missing inventory or restaurant means unavailable plus offered alternative, never silent substitution.
- One restaurant per cart; five-minute confirmations invalidated by edits; cancellation before PREPARING.

No application behavior or end-to-end success rate was measured in Stage 1.
