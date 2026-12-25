# Stage 2 — free Render deployment

Historical Stage 2 reference. Stage 3 retires the bootstrap generator and credentials; current setup and token endpoints are in the root README. Do not use the old bootstrap procedure for the current backend.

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

## Deployment setup reference

Create the free web service from this repository's blueprint. Do not select a paid workspace upgrade, paid service plan, charging trial, or Render database. Abort if the interface requires payment or a charging trial. Neon free is reserved for Stage 3; no database is necessary for this slice.

Render supplies `RENDER_EXTERNAL_URL`. If setting `PUBLIC_BASE_URL` explicitly, use the exact public HTTPS origin, without `/mcp`, query or credentials.

Generate a new synthetic token for that origin using the helper's `--base-url` option in a fresh protected directory. Configure `MCP_BOOTSTRAP_CREDENTIALS` from the generated hash descriptor, not the raw token. Keep `.inspector/token.txt` and `.inspector/client.json` local and owner-only. Do not paste credentials into chat, git, screenshots, URLs or deployment logs.

The full live acceptance requires Inspector tools/list and whoami to succeed with the valid token, missing/invalid/expired credentials to be refused, identity isolation, and uncached health at the actual Render URL. A local pass does not satisfy a live gate. Remote expired-token and second-user isolation are not yet tested; no additional credential was configured on the deployment during verification. Joe will separately configure the approved free ten-minute health monitor; no monitor is created by this project. Free hosting and a monitor do not guarantee uptime.

## Evidence so far

```text
Inspector modern tools/list: whoami; tools/call: {'user_id': 'alice'}
Inspector modern invalid token: refused (exit 3)
Inspector legacy tools/list: whoami; tools/call: {'user_id': 'alice'}
Inspector legacy invalid token: refused (exit 3)
27 passed in 3.13s
```

Ruff passed. Python and Inspector frozen lockfile installs passed. `render.yaml` passed structural validation against Render's official draft-2020-12 schema (the unused URI format was not checked).

## Live verification

Joe supplied `https://twiggy-genie-qdpl.onrender.com` and authorized reading the local `.inspector/` credentials. The local client URL was corrected to that origin's `/mcp`; the raw token and configured identity were not printed. The token matched its local descriptor and was unexpired when checked. Temporary Inspector configs were removed afterward.

| Probe | Observed result |
|---|---|
| GET `/health`, repeated | 200, `{ "status": "ok" }`; Cache-Control and CDN-Cache-Control both no-store |
| POST `/mcp`, missing token | 401, no redirect |
| POST `/mcp`, random invalid token | 401, no redirect |
| POST `/mcp`, valid tools/list | 200, exactly whoami, no redirect |
| POST `/mcp`, valid whoami | 200, returned identity matched local descriptor |
| Actual Inspector modern and legacy | tools/list and tools/call exit 0; identity matched descriptor |
| Actual Inspector invalid-token calls | Exit 3, authentication refused, in both modes |

These requests used the real `twiggy-genie-qdpl.onrender.com` Host successfully. No server source/configuration fix was needed. The Render account plan and GUI were not inspected; the blueprint still explicitly uses free. Remote expired-token and second-user isolation are not claimed. Stage 3 remains on hold until Joe confirms.

## Test it yourself in Inspector

From the repo root, run the installed pinned Inspector with the existing ignored config:

```sh
.tools/bun/bin/bun --bun node_modules/@modelcontextprotocol/inspector/clients/launcher/build/index.js \
  --web --config .inspector/client.json --server twiggy
```

Use `bun` instead of `.tools/bun/bin/bun` if Bun 1.5.0 is already on PATH. The command starts the local Inspector UI for your manual test; it is not a background service.

1. Open the Inspector's local browser address if it does not open automatically.
2. Select the configured `twiggy` server. The endpoint must be `https://twiggy-genie-qdpl.onrender.com/mcp`, using Streamable HTTP. The file supplies the Authorization header; do not paste the JSON array as a token.
3. Connect, open Tools, and list tools. Expect exactly `whoami`.
4. Call `whoami` with no arguments (`{}`). Expect the synthetic `user_id` from your local bootstrap descriptor.
5. For a failure check, disconnect, temporarily replace the Authorization header with `Bearer intentionally-invalid-token`, and reconnect. Expect authentication refusal/401. Restore the file-backed credential afterward.
6. Stop the Inspector terminal with Ctrl-C when finished. Tokens expire at the descriptor's expires_at; never post tokens or credential screenshots.
