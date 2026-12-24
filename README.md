# Twiggy Genie

Food ordering over authenticated remote MCP, with a FastAPI commerce backend and a React/TypeScript Genie frontend.

Deadline: **27 Dec 2026, 11:59 PM IST**. The live submission must remain available until **31 Jan 2027**.

## Status

Stage 1 dataset inspection is approved. Stage 2 (one authenticated remote MCP tool) is next; no application is deployed yet. M1–M6 and G1–G3 are not complete. No end-to-end eval results exist yet.

- [Brief](docs/BRIEF.md): source of truth, including confirmed 50% project / 50% walkthrough scoring.
- [Plan](docs/PLAN.md): build one stage at a time, with checks and approval between stages.
- [Dataset audit](docs/DATA_AUDIT.md): fields, conflicts, safety checks and accepted assumptions.
- [AI usage log](docs/AI_USAGE.md): assistance and actual verification.

## Deployment and cost policy

Python backend (FastAPI, official Python MCP SDK, Pydantic AI), React/TypeScript frontend, Render **free** web service, Neon **free** Postgres. Gemini free tier with configurable Groq free-tier fallback. No paid plans, paid calls or trials that later charge.

Render free services sleep after 15 minutes without traffic. Joe will configure a free monitor to ping `/health` every 10 minutes. Health must not query Postgres; monitoring is not an uptime guarantee. Do not use Render's 30-day free database.

## Secrets

Keep credentials out of git and logs. `.env` and `.env.*` are ignored except `.env.example`, which contains placeholders only. Environment setup and test-token instructions will be added with the implementation.
