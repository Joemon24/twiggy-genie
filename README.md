# Twiggy Genie

Food ordering over authenticated remote MCP, with a FastAPI commerce backend and a React/TypeScript Genie frontend.

Deadline: **27 Dec 2026, 11:59 PM IST**. The live submission must remain available until **31 Jan 2027**.

## Status

Stage 3 account/schema implementation passes local tests: repeatable seed, fresh-user eval tokens, database-token MCP auth, signup/login/logout and owned profiles. Neon and live Stage 3 verification remain pending; the deployed link's earlier Stage 2 checks do not establish Stage 3 deployment. Stage 4 follows Stage 3 without an intervening approval unless a decision or credential is missing. M1–M6 and G1–G3 are not complete; no ordering eval results exist yet.

- [Brief](docs/BRIEF.md): source of truth, including confirmed 50% project / 50% walkthrough scoring.
- [Plan](docs/PLAN.md): build one stage at a time, with checks and approval between stages.
- [Dataset audit](docs/DATA_AUDIT.md): fields, conflicts, safety checks and accepted assumptions.
- [AI usage log](docs/AI_USAGE.md): assistance and actual verification.

## Deployment and cost policy

Python backend (FastAPI, official Python MCP SDK, Pydantic AI), React/TypeScript frontend, Render **free** web service, Neon **free** Postgres. Gemini free tier with configurable Groq free-tier fallback. No paid plans, paid calls or trials that later charge.

Render free services sleep after 15 minutes without traffic. Joe will configure a free monitor to ping `/health` every 10 minutes. Health must not query Postgres; monitoring is not an uptime guarantee. Do not use Render's 30-day free database.

## Secrets

Keep credentials out of git and logs. `.env` and `.env.*` are ignored except `.env.example`, which contains placeholders only. `.inspector/` is ignored and holds protected local test credentials. The application does not load `.env` implicitly; export the documented environment variables.

## Backend setup

Python **3.13.11**, uv **0.12.23**, Bun **1.5.0**. Runtime dependencies are exactly pinned in `pyproject.toml`, with transitive versions and hashes in `uv.lock`. Inspector **2.20.0** is pinned in `package.json` and `bun.lock`; it is development tooling only. Pydantic AI will be selected and pinned when the agent stage is built.

```sh
uv sync --frozen
bun install --frozen-lockfile --ignore-scripts
```

Privately copy `.env.example` to ignored `.env` and set `DATABASE_URL` to the Neon connection string. Never print or commit it. For local development set `PUBLIC_BASE_URL=http://127.0.0.1:8000`; on Render leave it unset to use `RENDER_EXTERNAL_URL`.

```sh
uv run --env-file .env --frozen python -m twiggy_genie.seed
uv run --env-file .env --frozen uvicorn twiggy_genie.app:create_app --factory --host 127.0.0.1 --port 8000
```

The seed command creates missing tables and inserts missing catalogue rows, preserving existing inventory/account data. It does not migrate existing columns. Use an empty Neon database for the first setup. Prices are converted from integer rupees to integer paise. The source files remain unchanged.

`DATABASE_URL` is optional only so `/health` remains available during missing/outage configuration. Account endpoints return 503 without it, and MCP fails closed. The app never creates tables, seeds or opens a DB connection at startup/health. Production storage must be Postgres with TLS; SQLite is injected only by tests.

## Accounts and test tokens

| Endpoint | Contract |
|---|---|
| POST `/api/eval/token` | Profile JSON with diet, allergens, city and optional budget (default 500 rupees); always creates a fresh user and returns exactly `{ "token": "..." }`. |
| POST `/api/auth/signup` | JSON email, password (12–128 characters), and nested profile; creates account, returns user_id, sets browser session cookie. |
| POST `/api/auth/login` | JSON email and password; sets a new session cookie and returns user_id. |
| POST `/api/auth/logout` | Revokes the current bearer/cookie session and clears the cookie. |
| GET / PUT `/api/profile` | Read/update only the authenticated user's profile; updates increment its version. |

All four brief diets are accepted: veg, jain, eggetarian, nonveg. City names are canonicalized; unsupported cities/allergens are rejected. Budget input is rupees with at most two decimals; profile responses use integer `budget_paise`. Address/lat/lng must be supplied together or omitted together for a clearly labelled synthetic city address. Source-city average coordinates define demo locations, not geocoded real addresses.

Treat the eval response token as secret: use it only in `Authorization: Bearer ...` for `/mcp` or REST. Never paste a token into chat, logs, URLs or git. Tokens are 32 random bytes, expire after 24 hours by default, and only SHA-256 hashes persist. Passwords use Argon2id. Browser cookies are HttpOnly/SameSite=Lax and Secure on HTTPS (HTTP is permitted only for local loopback development); cookie mutations require the exact application Origin. Public signup/login/eval also refuse an explicitly foreign Origin. Logout revokes that session for both REST and MCP. No password reset, email verification, or full OAuth login is implemented.

Stage 2's `MCP_BOOTSTRAP_CREDENTIALS` and generator are retired; old bootstrap tokens grant no access. Existing `.inspector/` files are ignored and not reused by automated tests. The temporary `whoami` tool now returns the database user's ID. Fetch a fresh eval token before any new manual Inspector check; the expired manual check is skipped as requested.

## Checks

```sh
uv run --frozen ruff check twiggy_genie tests
uv run --frozen python -m pytest -q
bun scripts/check_secrets.ts
```

Tests launch disposable localhost servers and stop them afterward. The secret check examines staged blobs for known credential patterns and `.env` files; it is not a guarantee against every possible secret format. Run it before every commit and inspect the staged diff.

Verified locally on 25 Dec 2026: **55 tests passed in 3.81s**, plus Ruff. Includes two complete source-matching seeds, all eval diets, invalid inputs, real HTTP eval-token-to-MCP calls, revoked/expired sessions, cookie CSRF, profile isolation, and disconnected-DB health. SQLite logic checks do not establish Postgres locking, Neon connectivity or live deployment. These are not M6 ordering evals.

## Connect MCP Inspector

After a fresh eval token has been saved privately in an ignored Inspector config (old bootstrap files do not work), these are the Inspector CLI commands:

```sh
bun --bun node_modules/@modelcontextprotocol/inspector/clients/launcher/build/index.js --cli \
  --config .inspector/client.json --server twiggy --method tools/list --format json
bun --bun node_modules/@modelcontextprotocol/inspector/clients/launcher/build/index.js --cli \
  --config .inspector/client.json --server twiggy --method tools/call --tool-name whoami --format json
```

The automated Inspector tests isolate client configuration and OAuth state in temporary files and do not use personal client profiles. Set `BUN_EXECUTABLE` if Bun is not on PATH. Test tokens are disposable synthetic identities, not real accounts.

## Render deployment

See [Stage 2 deployment](docs/STAGE2_DEPLOYMENT.md). `render.yaml` explicitly selects `plan: free`, creates no database, and disables automatic deployment between approved stages. Runtime health is `GET /health`; authenticated Streamable HTTP is exactly `/mcp` with no trailing-slash redirect. The public MCP origin is taken from `PUBLIC_BASE_URL`, or Render's automatic `RENDER_EXTERNAL_URL`.

**Live origin:** https://twiggy-genie-qdpl.onrender.com — health at `/health`, MCP at `/mcp`.

Historical Stage 2 live checks passed on 24 Dec: health and authenticated list/call 200, missing/invalid tokens 401, modern/legacy Inspector success and failure. Stage 3 requires a private Render `DATABASE_URL`, explicit schema/seed run and deployment before those results apply to database auth. `render.yaml` remains free with auto-deploy off. No Neon integration, monitor or model integration is claimed active by this implementation session.
