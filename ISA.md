---
phase: climbing
milestone: stage-2
---

# Twiggy Genie acceptance criteria

## Ideal State

### L3
Food ordering through Genie and external MCP clients is safe, understandable and demonstrably correct on the free live deployment.

### L2
The approved brief and staged plan define the destination; each stage delivers a small working slice with reproducible evidence.

- Python commerce and MCP services share enforced safety rules.
- Genie makes tool use and explicit checkout approval visible.
- Each user's data is isolated, and prices and constraints are computed by code.
- Free deployment and honest resumable evals remain usable through 31 Jan 2027.

### L1
Implement M1–M6 and G1–G3 in the approved build order in `docs/PLAN.md`. Keep required endpoints/tool names exact, preserve supplied dataset IDs, and report fixture conflicts separately. No bonus work until the required scope works on the live link. Stop between stages for Joe's approval.

## Vision

Joe can explain and demonstrate why an authenticated assistant can act for exactly one user, why unsafe ordering is refused, and what each check actually proves.

## Scope of this milestone

Stage 2 only: one read-only diagnostic MCP tool, bearer authentication, database-free health, free Render deployment configuration, and a real MCP Inspector connection. Stage 3 introduces persistent users, profiles and the eval-token endpoint; no commerce responses are fabricated in Stage 2.

## Criteria and test strategy

| ID | Criterion | Falsifying probe | Status |
|---|---|---|---|
| S2-1 | `/health` returns public, uncached liveness without database or model access. | HTTP test with no database/model config; require both cache-control headers. | Passed: test_health_is_public_uncached_and_needs_no_database_or_model |
| S2-2 | `/mcp` speaks Streamable HTTP at the exact path without redirect. | Official SDK and Inspector tool-list/call over real HTTP. | Passed locally: modern/legacy SDK and actual Inspector tests; no-redirect test |
| S2-3 | Missing, invalid and expired bearer credentials cannot execute a tool. | HTTP auth tests for each case. | Passed: test_mcp_rejects_bad_credentials (9 cases) |
| S2-4 | Tool identity derives only from the verified token and stays isolated across users. | Concurrent HTTP calls for two users; attempted argument spoof. | Passed: concurrent callers and argument-spoof tests |
| S2-5 | The diagnostic tool exposes typed input/output and no credentials. | Inspect tool schemas and structured response. | Passed: official SDK schema/result tests |
| S2-6 | Host/origin checks remain enabled for the configured deployment. | Untrusted Host and Origin HTTP requests. | Passed locally: test_untrusted_host_and_origin_are_refused |
| S2-7 | Dependencies resolve together and are exactly locked. | Frozen uv sync, lint and tests. | Passed: frozen uv/Bun installs; Ruff; 27 tests |
| S2-8 | Free-only Render deployment passes authenticated Inspector and negative auth checks remotely. | Real live endpoint checks; no local substitute. | Live protocol passed at https://twiggy-genie-qdpl.onrender.com/mcp: modern/legacy Inspector list/call exit 0; invalid token exit 3; missing/invalid HTTP 401; health HTTP 200/no-store. Blueprint is free; account plan not inspected. |

## Anti-criteria

- No secrets, local credential files or personal configuration in commits or logs.
- No paid service, paid model call, charging trial, background monitor or Stage 3 implementation.
- No claim that local tests establish live deployment or complete M3.

## Decisions

- Joe approved Stage 1 and the Python stack, free Render plus Neon, Gemini plus configurable Groq free fallback, and assumptions in `docs/DATA_AUDIT.md` on 24 Dec 2026.
- Stage 2 uses expiring hashed bootstrap credentials for separate synthetic identities. Database-backed token issuance/revocation remains Stage 3. No default token grants access.
- The temporary `whoami` tool proves auth without inventing catalogue/cart data; it will be removed when required commerce tools land.
- Render connection is not installed and browser access is unavailable. Local work proceeds; deployment remains unverified until access exists.
- Joe supplied the deployed Render URL and authorized the local Inspector credential files for direct verification. The ignored client config URL was corrected to the `-qdpl` hostname; live calls accept that Host without server changes. No credential contents were printed or committed. Stage 3 remains on hold until Joe confirms.
- Work remains in one session as requested. Project tests provide deterministic checks; no model-based review or automated personal infrastructure is assumed available.

## Status

Recovery verification: the repository was relocated outside iCloud Desktop. The virtual environment was recreated with Python 3.13.11 and uv sync --frozen; Ruff passed and all 27 tests passed in 5.47s, including actual Inspector modern/legacy calls and invalid-token refusal. The pending verification docs are ready for commit; Stage 3 remains on hold. No application code/configuration changed.

Stage 1 docs/data pushed in `499040f`; compatible dependencies in `fa38f2d`; auth/health slice in `92556e5`; local Inspector/Render handoff in `4a8b838`. Combined local suite: 27 tests passed in 3.13s; Ruff passed. Live health returned 200 twice with both no-store headers; valid MCP listing/call returned 200 without redirects; missing/invalid tokens returned 401. Actual Inspector modern/legacy listing and identity calls exited 0, matched the local descriptor, and invalid-token calls exited 3. Host accepted: twiggy-genie-qdpl.onrender.com. Remote expired-token and second-user isolation remain untested; those paths passed locally. No browser-GUI acceptance or account-plan inspection is claimed. Stage 3 has not started and requires Joe's confirmation.
