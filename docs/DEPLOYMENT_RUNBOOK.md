# DeenFlow AI — Deployment Runbook

## 1. Branch & Line-Ending Discipline

- **Always develop and test on a non-`main` branch** (e.g., `fix/autonomous-production-audit`) before fast-forward merging or PR-merging into `main`.
- **LF Normalization (`.gitattributes`)**: Scripts, Markdown files, SQL migrations, workflows, and `data/tanzil/quran-uthmani.txt` are enforced as `eol=lf`. On Windows clones, verify `git ls-files --eol data/tanzil/quran-uthmani.txt` prints `i/lf w/lf`; otherwise remove the working file and run `git checkout -- data/tanzil/quran-uthmani.txt`. Never run `git rm --cached`.
- **Pre-push Local Test Suite**:
  - JavaScript tests: `node --test tests/*.mjs` (expect `50/50 pass, 0 fail`).
  - Python tests (on Ubuntu/Linux with `fonts-hosny-amiri`, `fonts-dejavu-core`, `librsvg`/`libraqm`):
    `python3 -m unittest discover -s tests -t tests -p 'test_*.py'` (expect `284/284 OK`).
  - Font audit: `python3 visual/font_audit.py`.

## 2. GitHub Actions Deployment

Merging to `main` automatically deploys workflow configuration changes and runs path-filtered verification suites:
- **`Phase 11 - Complete system regression`** validates full repository invariants without external AI inference.
- **`Phase 15` -> `Phase 18` -> `Phase 19` -> `Phase 20`/`22`** prepares the next IST day (`DRAFT` -> `ENCRYPTED_REVIEW_READY` -> `SCREEN_PASS` -> GitHub Pages -> `READY` reservation) without triggering Instagram publication.
- **`Phase 30 - Autonomous quality assurance`** runs `isolated-tests` (`unittest` + `node --test` + `font_audit.py` + `phase11_gate.py`) and `live-readonly` (`scripts/phase30_qa.py` + `scripts/phase10_meta_reconcile.py`).

## 3. Cloudflare Workers Deployment

Do **not** delete or recreate existing Workers (`deenflow-phase3`, `deenflow-publisher`, `deenflow-release-scheduler`).

### Updating `deenflow-release-scheduler` (`worker/release_scheduler.mjs`)
- **Active entrypoint filename on Cloudflare**: `scheduler.mjs` (`main_module: "scheduler.mjs"`).
- **Preferred update method (via CI script or Cloudflare API `/content` endpoint)**:
  - Upload multipart form with `metadata: {"main_module": "scheduler.mjs"}` and script module `scheduler.mjs` from LF-normalized `worker/release_scheduler.mjs` using `PUT /accounts/<ACCOUNT_ID>/workers/scripts/deenflow-release-scheduler/content` (which preserves existing D1 binding `DB`, secret binding `GITHUB_DISPATCH_TOKEN`, `observability`, `compatibility_date`, and all 3 cron triggers).
  - If using the full `/workers/scripts/deenflow-release-scheduler` PUT endpoint instead of `/content`, you **must** include `"keep_bindings": ["secret_text"]`, explicit `bindings` (`DB` -> D1 `d32741aa-85de-4d70-9db0-bbe4f46c5b79`), and `observability` settings so existing secrets and logs are never stripped.
- **Post-deploy Worker Verification**:
  1. `GET /accounts/<ACCOUNT_ID>/workers/scripts/deenflow-release-scheduler/settings` -> confirm `DB` binding, `GITHUB_DISPATCH_TOKEN` (`secret_text`), and `observability.logs.enabled: true`.
  2. `GET /accounts/<ACCOUNT_ID>/workers/scripts/deenflow-release-scheduler/schedules` -> confirm all 3 crons:
     - `23,30,47 2 * * *` (07:53 warmup, 08:00 primary, 08:17 catch-up IST)
     - `30 3,4,5 * * *` (09:00, 10:00, 11:00 IST recovery window)
     - `52 9,13,15 * * *` (15:22, 19:22, 21:22 IST next-day preparation)
  3. Confirm `workersInvocationsAdaptive` GraphQL telemetry records `status: "success"` and non-zero `subrequests` when dispatch triggers.

### Updating `deenflow-phase3` or `deenflow-publisher`
- Use `scripts/phase3_deploy_worker.py` (reads existing script metadata and binds D1 cleanly) or CI workflow `.github/workflows/phase3-cloudflare.yml` / `.github/workflows/phase10-publisher.yml`.

## 4. Database Migrations (`db/migrations/`)

1. Apply new SQL migrations monotonically via D1 API (`phase6_seed_d1.py` / Wrangler D1) after backing up live D1 state cleanly via `/d1/database/<id>/export`.
2. Verify foreign-key integrity (`PRAGMA foreign_key_check;`) and triggers before running any pipeline job.

## 5. Production Rollout Checklist (Per Release)

1. `node --test tests/*.mjs` and `unittest` suite green locally and in `Phase 30` CI.
2. Live D1 schema + `posts`/`reservations` verified intact.
3. No `PUBLISHING` or `PUBLISH_UNCERTAIN` lock left open in `posts`.
4. `Phase 30` `live-readonly` (`phase30_qa.py` + `phase10_meta_reconcile.py`) exits `0` with `mismatches: 0`.
5. Verify `deenflow-release-scheduler` next scheduled tick logs `Dispatched ... HTTP 204` (`status: success`).
