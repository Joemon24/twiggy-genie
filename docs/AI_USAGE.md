# AI usage log

| Date | Assistance | Verification / limits |
|---|---|---|
| 2026-12-24 | Codex assisted with reading the brief/plan, inspecting every JSON/CSV dataset, summarizing all intents, checking public hosting/LLM/MCP documentation, and drafting the Stage 1 findings. | Read-only Node probes verified counts, IDs, relationships, types and CSV parity; no application tests, model calls or eval success metrics. Joe approved Stage 1 and selected the Python stack and free-only providers. |
| 2026-12-24 | Codex checked egg allergens and all 46 base dish names against diet/allergen/Jain labels; recorded approved decisions and added repository hygiene. | Zero mismatches in the named egg/meat/paneer/prawn/crab/peanut/Jain checks; recipe completeness is unknown. Source data unchanged. |
| 2026-12-24 | Codex checked official MCP v2 docs and installed source; pinned compatible Python dependencies; implemented the Stage 2 health/auth/identity slice and disposable token helper. | Frozen install/import probe passed. Ruff passed; 25 local tests passed over actual HTTP, including official SDK modern and legacy clients, concurrent identity isolation, bad/expired tokens and Host/Origin checks. Initial tests exposed import-path setup and a file-opening API error, both corrected. Sandbox socket binding required native approval. No LLM calls or live deployment. |
