# Twiggy Genie

Food ordering over authenticated remote MCP, with a FastAPI commerce backend and a React/TypeScript Genie frontend.

Deadline: **27 Dec 2026, 11:59 PM IST**. The live submission must remain available until **31 Jan 2027**.

## Status

Stage 1 is approved. Stage 2 now has a local authenticated MCP transport with one temporary read-only `whoami` tool. Deployment and live acceptance are pending Render access. M1–M6 and G1–G3 are not complete. No ordering eval results exist yet.

- [Brief](docs/BRIEF.md): source of truth, including confirmed 50% project / 50% walkthrough scoring.
- [Plan](docs/PLAN.md): build one stage at a time, with checks and approval between stages.
- [Dataset audit](docs/DATA_AUDIT.md): fields, conflicts, safety checks and accepted assumptions.
- [AI usage log](docs/AI_USAGE.md): assistance and actual verification.

## Deployment and cost policy

Python backend (FastAPI, official Python MCP SDK, Pydantic AI), React/TypeScript frontend, Render **free** web service, Neon **free** Postgres. Gemini free tier with configurable Groq free-tier fallback. No paid plans, paid calls or trials that later charge.

Render free services sleep after 15 minutes without traffic. Joe will configure a free monitor to ping `/health` every 10 minutes. Health must not query Postgres; monitoring is not an uptime guarantee. Do not use Render's 30-day free database.

## Secrets

Keep credentials out of git and logs. `.env` and `.env.*` are ignored except `.env.example`, which contains placeholders only. `.inspector/` is ignored and holds protected local test credentials. The application does not load `.env` implicitly; export the documented environment variables.

## Stage 2 local setup

Python **3.13.11**, uv **0.12.23**, Bun **1.5.0**. Runtime dependencies are exactly pinned in `pyproject.toml`, with transitive versions and hashes in `uv.lock`. Inspector **2.20.0** is pinned in `package.json` and `bun.lock`; it is development tooling only. Pydantic AI will be selected and pinned when the agent stage is built.

```sh
uv sync --frozen
bun install --frozen-lockfile --ignore-scripts
uv run python -m scripts.create_test_token --user-id demo-alice
export MCP_BOOTSTRAP_CREDENTIALS="$(cat .inspector/bootstrap.json)"
export PUBLIC_BASE_URL=http://127.0.0.1:8000
uv run --frozen uvicorn twiggy_genie.app:create_app --factory --host 127.0.0.1 --port 8000
```

The generator writes a raw token, hashed credential descriptor, and Inspector config to owner-only `.inspector/` files without printing credentials. It refuses to overwrite existing files. Tokens expire after one hour by default (`--hours 1` through `24`). Use a fresh protected directory or remove only your disposable generated files when regenerating. Never put bearer tokens in URLs or screenshots.

`whoami` returns only the synthetic user ID bound to the bearer token. Bootstrap auth stores only SHA-256 token hashes, identities and expiries in server configuration; empty configuration denies every MCP caller. This is not signup or persistent profile storage. Stage 3 replaces bootstrap auth with database-backed sessions and `POST /api/eval/token`; that endpoint does not exist yet.

## Checks

```sh
uv run --frozen ruff check twiggy_genie tests scripts/create_test_token.py
uv run --frozen python -m pytest -q
bun scripts/check_secrets.ts
```

Tests launch disposable localhost servers and stop them afterward. The secret check examines staged blobs for known credential patterns and `.env` files; it is not a guarantee against every possible secret format. Run it before every commit and inspect the staged diff.
