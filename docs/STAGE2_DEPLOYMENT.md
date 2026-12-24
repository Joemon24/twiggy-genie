# Stage 2 — free Render deployment

## Design and boundary

FastAPI owns `/health` and the application lifespan. The official MCP SDK owns `/mcp` and its bearer authentication; FastAPI route dependencies do not protect a mounted MCP application. The exact mount avoids an HTTPS-to-HTTP or trailing-slash redirect. Explicit Host/Origin allowlists come from the public origin; DNS-rebinding protection remains enabled.

The sole temporary tool is `whoami`. Its schema takes no identity argument and returns `{ "user_id": "..." }` from the authenticated token's subject. It reads no commerce data. Opaque random test tokens are stored only as SHA-256 hashes on the server, with identities and expiries. Every request is verified. No configured credentials means deny all callers.

Bootstrap auth is deliberately limited to Stage 2: no signup, database profiles, public token mint endpoint, OAuth login, token refresh or persistent revocation yet. Stage 3 replaces it with database sessions and the required fresh-user eval-token endpoint. The diagnostic tool is temporary.

## Deployment configuration

`render.yaml` defines one Python web service, explicitly free, with no Render database or paid add-ons. Auto-deploy is off so a git push does not deploy an unapproved stage. The build installs pinned uv and syncs the frozen production dependency set. The start command uses the platform's `$PORT`. `/health` returns `{ "status": "ok" }` and both `Cache-Control: no-store` and `CDN-Cache-Control: no-store` without querying a database or LLM.

Official references checked on 24 Dec 2026:

- [Python SDK ASGI mount and lifespan](https://py.sdk.modelcontextprotocol.io/run/asgi/)
- [SDK bearer verification](https://py.sdk.modelcontextprotocol.io/run/authorization/)
- [SDK deployment security](https://py.sdk.modelcontextprotocol.io/run/deploy/)
- [Inspector CLI](https://modelcontextprotocol.io/docs/tools/inspector/cli)
- [Render blueprint specification](https://render.com/docs/blueprint-spec)
- [Render automatic external URL](https://render.com/docs/environment-variables)
- [Render free-service limitations](https://render.com/docs/free)

## When Render access is connected

Create the free web service from this repository's blueprint. Do not select a paid workspace upgrade, paid service plan, charging trial, or Render database. Abort if the interface requires payment or a charging trial. Neon free is reserved for Stage 3; no database is necessary for this slice.

Render supplies `RENDER_EXTERNAL_URL`. If setting `PUBLIC_BASE_URL` explicitly, use the exact public HTTPS origin, without `/mcp`, query or credentials.

Generate a new synthetic token for that origin using the helper's `--base-url` option in a fresh protected directory. Configure `MCP_BOOTSTRAP_CREDENTIALS` from the generated hash descriptor, not the raw token. Keep `.inspector/token.txt` and `.inspector/client.json` local and owner-only. Do not paste credentials into chat, git, screenshots, URLs or deployment logs.

The live acceptance requires Inspector tools/list and whoami to succeed with the valid token, missing/invalid/expired credentials to be refused, identity isolation, and uncached health at the actual Render URL. A local pass does not satisfy this gate. Joe will separately configure the approved free ten-minute health monitor; no monitor is created by this project. Free hosting and a monitor do not guarantee uptime.

## Evidence so far

```text
Inspector modern tools/list: whoami; tools/call: {'user_id': 'alice'}
Inspector modern invalid token: refused (exit 3)
Inspector legacy tools/list: whoami; tools/call: {'user_id': 'alice'}
Inspector legacy invalid token: refused (exit 3)
27 passed in 3.13s
```

Ruff passed. Python and Inspector frozen lockfile installs passed. `render.yaml` passed structural validation against Render's official draft-2020-12 schema (the unused URI format was not checked). **Deployment is not yet performed or live-verified:** the Render plugin is not connected and browser access is unavailable.
