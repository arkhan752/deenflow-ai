# Phase 3 — Cloudflare setup (3.1–3.3)
Current: code and offline tests prepared; actual Cloudflare access requires owner setup. No secrets in repository, no production publishing.

## 3.1 — Workers AI
1. Open https://dash.cloudflare.com/ → Workers & Pages / Workers AI. Confirm Workers Free, AI dashboard, and sufficient remaining daily allocation (10,000 neurons across models; reset 00:00 UTC). Never upgrade or use paid fallback.
2. Use an account-scoped token with Workers AI Read and Edit. Reuse your existing Phase 0 token if correct. Copy account ID and token into GitHub Settings → Secrets and variables → Actions → New repository secret: CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN.
Account ID must be exactly 32 hexadecimal characters, not a token, URL, Zone ID or D1 database UUID. Use the Account ID copy button in Cloudflare's Workers & Pages overview, or the account ID segment of the dashboard URL. Do not expose secret values.
3. For database operations, create a separate account-scoped token with D1 Edit (read/list/create/query as required), saved as CLOUDFLARE_D1_API_TOKEN. Do not grant global admin or Meta scopes.
4. Never paste values in chat, commit, public issue or logs. Rotate credentials exposed in shared documents.

## 3.2 — endpoints
The script scripts/phase3_cloudflare.py uses Cloudflare's official /client/v4/accounts/{account_id}/ai/run/{model} endpoint with Bearer token. Models are GPT-OSS-20B, Llama 4 Scout and FLUX.1 Schnell (one step in the connectivity test). Text response and image Base64/signature checked; no religious content; no retries or paid fallback. Smoke test does not assess editorial accuracy or production visual quality.
Run GitHub Actions → Phase 3 - Cloudflare foundation → Run workflow (main), mode preflight first (no cloud calls; checks account ID format and token presence). Then select mode ai and tick free_plan_confirmation. Only run after confirming plan and remaining quota. The workflow cannot independently attest the billing plan.

## 3.3 — D1
Use mode d1 to look up or create exactly deenflow-db and run SELECT 1. If it already exists it is reused. Alternatively create it in Cloudflare dashboard → Storage & Databases → D1. Current free limits: 5 million rows read/day, 100,000 rows written/day, 5 GB aggregate, 500 MB per database. No paid upgrade.
Optional mode d1_initialize creates/reuses empty deenflow-db and applies db/migrations/0001_initial.sql, then checks all eight tables. Do not use this mode with an existing populated database. If interrupted, review actual schema before resuming; no destructive reset or blind retry. This is initial Phase 3.4 groundwork, not a final production migration/state machine. Offline SQLite tests are separate from D1 live tests; production Worker atomic batch, rights/state validation, recovery and binding are still required in 3.5.

## Official references
- https://developers.cloudflare.com/workers-ai/get-started/rest-api/
- https://developers.cloudflare.com/workers-ai/models/gpt-oss-20b/
- https://developers.cloudflare.com/workers-ai/models/llama-4-scout-17b-16e-instruct/
- https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/
- https://developers.cloudflare.com/workers-ai/platform/pricing/
- https://developers.cloudflare.com/d1/platform/pricing/
- https://developers.cloudflare.com/d1/platform/limits/
- https://developers.cloudflare.com/api/resources/d1/subresources/database/

All rights gates remain closed; Instagram remains disabled. The Phase 2 Pages artifact does not contain these files.

## Failure recovery (3 December 2026)
Run #2 stopped at the free-plan confirmation gate; run #3 stopped at the Account ID format gate. Both offline jobs succeeded; neither reached a Cloudflare API call. Update only the incorrect secret, run preflight, then run ai and d1_initialize (only for an empty database), each with the Free plan checkbox selected. A preflight pass confirms format/presence, not token validity or account ownership. Never paste secrets into chat or public logs.
