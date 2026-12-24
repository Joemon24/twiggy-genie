# Twiggy Genie: build plan

`docs/BRIEF.md` is the source of truth. Stage 1 was approved on 24 Dec 2026; verified findings and accepted assumptions are in `docs/DATA_AUDIT.md`.

## Context

- AccioJob India AI Open, AI Engineer Build track. Deadline: 27 Dec 2026, 11:59 PM IST.
- Availability is limited on 25-27 Dec, so the target is the deployed mandatory flow on 24 Dec.
- Scoring is 50% project and 50% walkthrough, so I must understand every part.
- Priority: M1-M6, then G1-G3, then bonus features.

## Stack

| Layer | Choice |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind, plain accessible UI |
| Backend | FastAPI, Pydantic |
| Database | Managed PostgreSQL, SQLAlchemy (no Alembic for now) |
| MCP | Official Python MCP SDK, version pinned |
| Agent | Pydantic AI with an MCP client, version pinned |
| Streaming | SSE |
| Deployment | Render free web service serving web app, API and `/mcp`; Neon free Postgres; live until 31 Jan 2027 |
| LLM | Gemini free tier; configurable Groq free-tier fallback |

Python is explicitly approved for this project. All services and model calls must remain free: no paid plans, paid APIs or trials that later charge. Stop and report if a requirement cannot be met free. Joe will configure a free monitor to ping database-free `/health` every 10 minutes; the application does not create a monitor.

## Architecture

A modular monolith.

```mermaid
flowchart TD
    Web["Genie web app"] --> Chat["Chat orchestration and approval"]
    Chat --> Client["MCP client"]
    Client --> MCP["Authenticated MCP server"]
    External["External MCP clients"] --> MCP
    MCP --> Commerce["Commerce services"]
    API["Commerce REST API"] --> Commerce
    Commerce --> DB[("PostgreSQL")]
```

- REST and MCP share the same commerce services.
- Genie calls the real MCP server.
- Commerce services enforce safety and never trust the agent.
- The database holds carts, confirmations and orders, not process memory.
- The LLM interprets language. It never calculates prices or bypasses restrictions.
- No Redis, vector database, microservices or complex agent graphs.

## Dataset inspection (before any schema)

Read the dataset README and all files. Check identifiers, relationships, city spellings, coordinates, opening hours, dish prep time, how veg, Jain and egg are encoded, allergen vocabulary, the 40 intents and their expected outcomes, and where injections appear. Never invent fields. Document every assumption.

## Data model

User, access token (one table for sessions and MCP), profile, restaurant, dish, cart, cart item, order confirmation, order, order item, order event, conversation, message (tool events as JSON).

- Money is stored as integer paise.
- Dataset IDs are preserved.
- Orders keep address and price snapshots.
- One restaurant per cart. Switching needs an explicit `clear_cart`.

## Auth and isolation

- Established password hashing; secure HttpOnly cookies for the browser; bearer tokens for MCP, with expiry and revocation.
- User identity never comes from model-generated arguments.
- Every cart, order, confirmation and conversation lookup checks ownership.
- `POST /api/eval/token` creates a fresh isolated user each call, with a default address and coordinates for the city. It accepts veg, jain, eggetarian and nonveg.

## Commerce rules

- Search filters: city, cuisine, diet, price, rating, spice, allergens, ETA.
- ETA = prep time + distance-based travel. Document speed and multi-dish assumptions.
- Cart: add, set quantity, remove, replace (atomic), view with fresh totals.
- Restrictions stated in a request are stored on the cart, can only tighten the profile, and are enforced at add, preview and place.
- Missing or unclear allergen data is unsafe for users with allergies.
- A request budget is a hard limit until the user raises it. A profile default budget triggers a warning that needs approval.
- Budgets use the full payable total.
- Closed restaurants are rejected at add, preview and place.
- Preserve `is_open` as authoritative; `open_hours` is display metadata, including overnight intervals.
- Empty allergen arrays mean no listed allergens in this synthetic dataset; missing or malformed arrays are unsafe for allergy-sensitive ordering.
- Zero additional demo fees; disclose this. ETA uses Haversine distance at 20 km/h and maximum dish prep time per cart. City-default coordinates are explicitly synthetic.
- Missing restaurants or inventory produce an honest unavailable response and an offered alternative, never a silent substitution.

## MCP tools

`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

- `add_to_cart(dish_id, quantity, mode=add|set, replace_dish_id, clear_cart)`. Set to 0 removes.
- Typed input and output schemas, bounded result sizes, per-request auth.
- Structured errors: `DIET_CONFLICT`, `ALLERGEN_CONFLICT`, `RESTAURANT_CLOSED`, `BUDGET_APPROVAL_REQUIRED`, `HIGH_VALUE_APPROVAL_REQUIRED`, `CONFIRMATION_EXPIRED`, `CART_CHANGED`.
- Descriptions and errors must work for an outside agent with no Genie prompt.

## Confirmation and checkout

1. Build the cart and call `preview_order`.
2. Validate availability, restrictions, address, totals and budget.
3. Store a confirmation bound to user, cart and profile state (proposed lifetime: 5 minutes).
4. Genie shows the preview and waits.
5. The user approves.
6. `place_order` revalidates and creates the order in one transaction.

- Orders above ₹2,000: `preview_order` returns `HIGH_VALUE_APPROVAL_REQUIRED` and no confirmation ID until called again with `acknowledged_total_paise` equal to the total.
- Genie's model never gets `place_order` or the acknowledgement field. Application code calls them through MCP after the user approves.
- Limitation to document: the server cannot prove that an external agent actually asked its user.
- Cart edits and checkout lock the same cart row. `orders.confirmation_id` is unique.
- A retry returns the existing order before checking expiry or cart version.

## Genie

One tool-calling agent with bounded steps and saved history. It asks one focused clarification when needed, handles "make it two" and "something less spicy", explains unavailable combinations honestly, and reports real tool results.

UI: signup and login, profile, streaming chat, tool trace, live cart, checkout confirmation, order tracking, loading and error states.

## Prompt injection

Return only the structured fields the agent needs, drop marketing descriptions from tool results, treat all free text as untrusted, and never let restaurant text affect permissions, approval or profile. Keyword detection is not the defence.

## Order status

PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED, calculated from `placed_at` with short demo timings. No background worker. Proposed cancellation rule: allowed before PREPARING.

## Tests and evals

Tests: cross-user access, diet and allergen rules, unsafe replacements, closed restaurants, invalid quantities, expired, foreign, changed and reused confirmations, concurrent checkout, budget and high-value approval, injected text, status and cancellation.

Evals: at least 25 intents through Genie and MCP, with scripted follow-ups, judged on database state. Report success rate, violations, tool calls, latency, tokens, cost, model and each failure. Never invent measurements.

Run small resumable batches within free daily limits. Record fixture conflicts separately. Handle provider rate limits with a clear message and bounded retry; fallback is configurable and free-tier only.

## Good to have, then extras

1. Streaming and a readable tool trace.
2. Live order updates in chat.
3. Preference memory from past orders, rechecked against current rules.

Then, if time allows: voice, Hinglish, group orders, contextual suggestions.

## Build order

1. Inspect the dataset.
2. Deploy a one-tool `/mcp` with bearer auth and test it in MCP Inspector.
3. Seed data, profiles, eval token.
4. Search, menu, cart, preview, place, with guardrail tests.
5. Genie with approval, then signup and profile UI.
6. Track, cancel, live tracking, preference memory.
7. Evals (5 intents first, then 25+), README, ARCHITECTURE.md, walkthrough practice.

## Documentation and understanding

README: setup, environment variables, test login, eval token, MCP connection, feature status, eval results, limitations, honest AI usage log. ARCHITECTURE.md: diagram, data model, request flow, auth, confirmation, guardrails, status simulator, trade-offs.

Each stage: design first, build a small piece, run checks, trace one success and one failure, and review the code until I can explain it.
