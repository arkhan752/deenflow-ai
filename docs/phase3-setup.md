# Phase 3 — Cloudflare setup (3.1–3.5)
Current: Phase 3 foundation complete; live AI, D1 and existing Worker verification passed. DRY_RUN; no production publishing. No secrets in repository, no production publishing.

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
Optional mode d1_initialize creates/reuses empty deenflow-db and applies db/migrations/0001_initial.sql, then checks all eight tables. If the database already contains exactly the expected tables and matching schema definitions, this mode verifies them without changing data. Unexpected or incomplete schemas stop for manual review; no destructive reset or blind retry. This is initial Phase 3.4 groundwork, not a final production migration/state machine. Offline SQLite tests are separate from D1 live tests; production Worker atomic batch, rights/state validation, recovery and binding are still required in 3.5.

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

## Latest setup (after successful preflight #6)
- Preflight passed; subsequent ai_d1 run #9 verified all three live AI endpoints and the D1 schema, indexes and triggers.
- Run Phase 3 - Cloudflare foundation on main, select ai_d1 and tick the Free plan checkbox. This combines all three inference tests and D1 creation/verification in one manual run; separate ai and d1_initialize modes remain available if one fails.
- D1 migration verifies all required table, index and trigger SQL definitions. Example duplicate/cooldown tests: python3 tests/test_phase3_schema.py. They use an isolated SQLite in-memory database, not production rows. Read-only remote inspection: SELECT name,type FROM sqlite_master WHERE type IN ('table','index','trigger'); SELECT ayah_id,COUNT(*) FROM used_ayahs GROUP BY ayah_id HAVING COUNT(*)>1; SELECT canonical_id,COUNT(*) FROM used_hadiths GROUP BY canonical_id HAVING COUNT(*)>1.

## 3.5 — Worker foundation and deployment
- worker/index.mjs implements public GET /health; bearer-authenticated GET /internal/history (bounded pagination), GET /internal/status (schema or post status), and POST /internal/reserve (locked with HTTP 423 until verified-source integration). The internal reserveVerifiedBatch helper uses parameterized D1 batch statements for atomic date, topic, reference and idempotency constraints, but is not exposed over HTTP. Source-specific integrity and grade verification and idempotent publish reconciliation remain later phase requirements.
- A scheduled handler exists but is a harmless DRY_RUN no-op. No actual cron schedule or Meta calls are installed in Phase 3.
- Once ai_d1 succeeds, create a new account-scoped Cloudflare API token with Workers Scripts Edit, save as CLOUDFLARE_WORKER_API_TOKEN in GitHub Actions secrets. Also save a private random ASCII INTERNAL_APP_SECRET (32–512 characters without spaces) there, reusing the Phase 0 secret if strong and private. Never send token or secret values in chat.
- Ensure your account workers.dev subdomain is configured in Cloudflare dashboard. Run Phase 3 - Worker deployment on main with Free plan confirmation checked. The script checks initialized D1 schema, refuses to overwrite an existing deenflow-phase3 Worker, uploads only the safe Worker module with D1 and encrypted secret bindings, enables its workers.dev route, then probes public health, denied unauthenticated access, authenticated status and history, and reservation lock. If partial deployment occurs, inspect dashboard before retrying; no overwrite or deletion by this workflow.
- Official D1 transactional batch: https://developers.cloudflare.com/d1/worker-api/d1-database/ ; Worker upload metadata: https://developers.cloudflare.com/workers/configuration/multipart-upload-metadata/ ; Worker upload API: https://developers.cloudflare.com/api/resources/workers/subresources/scripts/methods/update/ .

## Latest live results and Worker 404 recovery
- Combined live run #9: https://github.com/arkhan752/deenflow-ai/actions/runs/47174656750 passed writer, critic, FLUX, D1 SELECT 1 and eight-table schema readback.
- Worker deployment run #1: https://github.com/arkhan752/deenflow-ai/actions/runs/47175558360 failed with HTTP 404 after D1 schema verification, before upload confirmation. The old log did not identify which Worker API call failed. Account workers.dev subdomain lookup is the first suspect, not a proven cause. The script now reports the exact stage and retries only public health GET during propagation.
- In Cloudflare Workers & Pages, verify/register the free account workers.dev subdomain if absent. Do not rename an existing subdomain. Check the existing Worker deployment token has Workers Scripts Edit scoped to the same account. No need to recreate AI/D1 tokens or database. Run a NEW Phase 3 - Worker deployment workflow from main, not Re-run jobs on the old commit. Free plan confirmation required. If the Worker already exists, stop and inspect it rather than overwrite or delete.
- Official subdomain endpoint: https://developers.cloudflare.com/api/resources/workers/subresources/subdomains/methods/get/ ; routing: https://developers.cloudflare.com/workers/configuration/routing/workers-dev/ .

## Phase 3 closure — 4 December 2026 IST
- Deployment run #3 (47177527961) uploaded the Worker, configured its bindings and enabled workers.dev but failed the public health probe. Run #4 was correctly blocked because the Worker already existed. The root cause of the earlier health failure was not conclusively captured.
- Recovery script now verifies existing deployed code and bindings before authenticated probes, reads route state, uses an explicit health-check User-Agent and reports sanitized HTTP diagnostics. It never overwrites an existing Worker. Recovery run 47178115523 (https://github.com/arkhan752/deenflow-ai/actions/runs/47178115523) completed successfully: exact code and expected bindings, route, public health, rejected unauthorized access, authenticated D1 status, history and locked reservation all passed. 23 Python and 9 Worker offline tests passed. No AI calls or new resource creation in recovery.
- Verified public Worker health: https://deenflow-phase3.arkhan752a.workers.dev/health . Existing Worker verification workflow is manual-only after the initial owner-requested recovery check.
- Steps 3.1–3.5 infrastructure foundation complete. The reservation HTTP endpoint intentionally returns 423; scheduled handler is DRY_RUN, no actual cron or Instagram publishing enabled. Future phases must implement verified content and publication gates. Source-rights approval remains pending; no paid upgrade performed. Free-plan/quota monitoring remains required.
