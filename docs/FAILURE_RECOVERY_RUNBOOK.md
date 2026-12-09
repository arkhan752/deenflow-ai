# DeenFlow AI — Failure Recovery Runbook

## Emergency Stop Controls

- **Immediate global publish freeze**: Do NOT delete Worker scripts; temporarily disable scheduled dispatches via D1 (`INSERT` / inspect `PUBLISH_UNCERTAIN`) or remove `READY` status / toggle kill switch config in `config/publisher_config.json` / GitHub Actions workflow disable, depending on blast radius.
- **Never manually overwrite `PUBLISHED` or `PUBLISH_UNCERTAIN` states in D1** before confirming actual state on Instagram via `scripts/phase10_meta_reconcile.py`.

---

## Runbook 1: Missed `08:00 AM IST` Daily Publication Window

**Symptoms**:
- No Instagram post published between `08:00` and `09:00 IST`, and no `Phase 21` run triggered at `02:23–02:47 UTC`.
- Cloudflare GraphQL `workersInvocationsAdaptive` shows `deenflow-release-scheduler` with `status: "scriptThrewException"`, `subrequests: 0`.

**Root Causes**:
1. Cloudflare Workers runtime rejection on `fetch(..., { redirect: "error" })` when `fetch_redirect_error` compatibility flag is unset (fixed in Worker v10 using `redirect: "manual"` with explicit `3xx` check), or trailing whitespace/newline in Worker secret `GITHUB_DISPATCH_TOKEN`.
2. Expired, revoked, or under-scoped `GITHUB_DISPATCH_TOKEN` (logs `GitHub dispatch failed: ... HTTP 401/403/404` on Worker v9+).
3. GitHub `schedule:` cron delay (`2–13h` queue lag during UTC peak minutes).

**Recovery Steps**:
1. Query Cloudflare GraphQL `workersInvocationsAdaptive` + Worker logs (`Workers Observability` in Cloudflare Dashboard -> `deenflow-release-scheduler`).
2. If HTTP 401/403/404 appears, generate a fine-grained GitHub PAT (`arkhan752/deenflow-ai` -> `Actions: Read and write`, `Contents: Read`), paste **without spaces or newlines** into Cloudflare Worker `deenflow-release-scheduler` -> `Settings` -> `Variables and Secrets` -> `GITHUB_DISPATCH_TOKEN`.
3. Verify tomorrow's/today's D1 state (`SELECT post_id, publish_date, state FROM posts ORDER BY publish_date DESC LIMIT 5;` + `reservations`).
4. Only if `today` (IST) has `state='READY'`, no `PUBLISHED` post for today, and current IST time is inside an authorized catch-up window (`<= 12:00 IST`), manually dispatch `.github/workflows/phase21-pilot.yml` with `publish=true` and `release_date=<YYYY-MM-DD>`. Never trigger `publish=true` outside policy hours or after an uncertain post without Meta API verification first.

---

## Runbook 2: Deterministic Slide Overflow (`HOLD / Text overflow at minimum font size: <field>`)

**Symptoms**:
- `PHASE15_RENDER` outcome is `HOLD` with `"reason": "Text overflow at minimum font size: footnotes"` (or `arabic` / `urdu` / `reference`).

**Constraints**:
- **NEVER** truncate, normalize, or edit verbatim Tanzil Arabic, QuranEnc Urdu, or HadeethEnc Urdu/metadata text.

**Recovery Steps**:
1. Check `execution_logs` for `run_id='PHASE15-<date>'`: if `PHASE15_LOCAL_LAYOUT_V3` has **not** yet run for that `draft_sha256`, `scripts/phase15_review.py` automatically skips `daily_backup.prepare()` and retries local compact panel tiers (`visual/premium.py`: `(42,36,24)` -> `(42,34,24)` -> `(40,32,23)` for Qur'an; `(36,24)` -> `(32,23)` for Hadith) using **0 AI calls**.
2. Trigger `Phase 15 - Critic and one-shot private carousel` (`workflow_dispatch`) to apply local layout recovery without losing the existing `PROSE_PASS` critic or image admission.
3. If the sacred text genuinely exceeds even the minimum readable compact tier (`(40,32,23)` / `(32,23)`), let `Phase 15` proceed automatically to `daily_backup.prepare()` on the next run so an alternate distinct topic/pair renders cleanly without regeneration.

---

## Runbook 3: `NO_RENDERABLE_DISTINCT_BACKUP` / `SCREEN_HOLD` on Next-Day Prep

**Symptoms**:
- `Phase 18` records `SCREEN_HOLD` on primary candidate; subsequent `Phase 15` exits `PHASE15 HOLD NO_RENDERABLE_DISTINCT_BACKUP` or `SmokeError`.

**Checks & Recovery**:
1. Check `execution_logs` for `BACKUP-<date>-<hash16>*` (`BACKUP_VECTORS`) and `PHASE9_AI_ADMISSION` for `post_date=<date>`:
   - Confirm `LIMITS["embedding"]` (`scripts/phase9_budget.py`, currently `6`) was not exhausted.
   - Check D1 `post_topic_metadata` cosine scores of `batch1..batch4`.
2. **Never weaken semantic thresholds** without explicit owner authorization recorded in `config/topic_engine_config.json` (`autonomous_review_threshold: 0.76`, hard reject `0.82`).
3. If a `BACKUP_POOL_CHANGED` error occurs: confirm nobody altered candidate ordering or text in `batch1`/`batch2`/`batch3` (`config/phase14_generation.json` or `config/dynamic_backup_writers.json` `"writers"`). New backup candidates must be appended in an isolated new pool section (e.g., `writers_batch4`) so prior cached `BACKUP_VECTORS` hashes stay immutable.
4. Confirm Phase 28 holdout batches (`phase28-semantic.yml`) progress cleanly within daily `LIMITS["semantic_calibration"] = 8` quota (`40/60` completed as of `2026-12-09`).

---

## Runbook 4: `PUBLISH_UNCERTAIN` or Meta Container Mismatch

**Symptoms**:
- `phase21_publish.mjs` timed out or failed after `claim` (`state='PUBLISH_UNCERTAIN'`), blocking subsequent scheduled runs.

**Recovery Steps**:
1. **Do NOT re-publish blindly**. First run read-only Meta reconciliation locally or inspect `Phase 30 - Autonomous QA` (`scripts/phase10_meta_reconcile.py`):
   `python3 scripts/phase10_meta_reconcile.py`
2. Check Instagram account feed / Graph API (`/<ig_user_id>/media?fields=id,caption,media_type,timestamp,children{id}`) to verify whether Meta actually published the carousel.
3. Only after human confirmation with Meta evidence: either record the real `instagram_media_id` and `PUBLISHED` state + `used_ayahs` / `used_hadiths` / `post_topic_metadata`, or mark the unused failed attempt per `docs/phase21-seven-day-pilot.md` before re-reserving a new release.
