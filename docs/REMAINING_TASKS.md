# DeenFlow AI — Remaining Tasks & Owner Checklist

Items below are the post-handover operational checks remaining after fixing `release_scheduler.mjs`, unlocking the `0.76` semantic threshold, recording `PHASE28_LABEL_REVIEW`, and autonomously staging **`2026-12-10` (`SUPERVISED-2026-12-10-AKHLAQ-10`)** as `READY`.

---

## Priority 1 — Confirm `deenflow-release-scheduler` v10 Live Dispatch (`HTTP 204`)

- **Why**: Worker v10 (`worker/release_scheduler.mjs`, replacing `redirect: "error"` with `redirect: "manual"` + `3xx` check) deployed at `2026-12-08T18:21:13Z`. Morning crons (`02:23–05:30 UTC` on `2026-12-09`) executed without exceptions, returning early because `2026-12-09` had no `READY` post.
- **When**:
  - **`09:52 UTC` (`15:22 IST`) today (`2026-12-09`)**: First post-v10 call to `dispatch(env, "phase21-pilot.yml", {publish:false})` (validates `GITHUB_DISPATCH_TOKEN`).
  - **`02:23–02:47 UTC` (`07:53–08:17 IST`) tomorrow (`2026-12-10`)**: Live scheduled publication of `SUPERVISED-2026-12-10-AKHLAQ-10`.
- **Action**:
  1. Check Cloudflare Dashboard -> `Workers & Pages` -> `deenflow-release-scheduler` -> `Observability` / `Logs` after `15:22 IST`:
     - If logs show `Dispatched phase21-pilot.yml HTTP 204`: **scheduler dispatch and `GITHUB_DISPATCH_TOKEN` are confirmed**.
     - If logs show `GitHub dispatch failed: ... HTTP 401` / `403` / `404`: generate a fine-grained GitHub PAT for `arkhan752/deenflow-ai` (`Actions: Read and write`, `Contents: Read`) and update `GITHUB_DISPATCH_TOKEN` in Cloudflare Worker Secrets **with zero spaces or newlines**. (Note: GitHub Actions `schedule:` crons in `.github/workflows/phase21-pilot.yml` still act as an independent fallback.)
  2. Expect `Phase 30 - Autonomous quality assurance` crons after `12:00 IST` on `2026-12-09` (`12:45 IST` & `22:45 IST`) to report `TODAY_PUBLICATION_MISSING` because `2026-12-09` was intentionally skipped; it recovers cleanly once `2026-12-10` publishes at `08:00 IST`.

---

## Priority 2 — Complete Final `20/60` Holdout Pairs in `Phase 28`

- **Status**: `PHASE28_LABEL_REVIEW` (`100/100` labels approved by `arkhan752`, `log_id 376`), training **`40/40`** complete, holdout **`40/60`** evaluated (`2026-12-08`–`09` used full `8/day` `semantic_calibration` budget).
- **Remaining**: The final **`20/60`** holdout pairs (`5` calls) will advance automatically via scheduled `.github/workflows/phase28-semantic.yml` on `2026-12-10` UTC (`09:40 IST`). After `60/60` finishes, run `Phase 28 - Quota-free live semantic readiness audit` to review formal benchmark metrics alongside the active `0.76` operational gate.

---

## Priority 3 — Retire External ChatGPT Scheduled Tasks (Post-Verification Only)

- **Why**: Keep the 3 ChatGPT scheduled tasks temporarily as passive fallback only until `2026-12-10`'s autonomous morning cycle completes end-to-end.
- **When**: Only **after** both:
  - Priority 1 shows `deenflow-release-scheduler` v10 returning `HTTP 204` on live ticks, AND
  - `SUPERVISED-2026-12-10-AKHLAQ-10` publishes autonomously to Instagram at **`08:00 AM IST` on `2026-12-10`** with `Phase 30` `META_RECONCILE` confirming `MATCH`.
- **Action**: Disable/delete the 3 redundant ChatGPT scheduled reminder tasks (`10:15 PM`, `08:00 AM`, `08:30 AM` IST) in ChatGPT UI.

---

## Priority 4 — Certify Dynamic Pair Publication (`Phase 27`)

- Run `.github/workflows/phase27-certification.yml` after the first dynamically sourced Phase 27 approved pair publishes live on Instagram (`dynamic_live_post_count >= 1`) to verify `certified: true`.

---

## Priority 5 — Locked Future Extensions (Not Active / Blocked)

- **Instagram Audio / Music**: Not supported cleanly for static carousel API workflows and not authorized (`config` locked).
- **Facebook Page Auto-Posting**: Blocked (requires dedicated Facebook Page token + separate rights clearance).
- **Commercialization / Affiliate Links**: Blocked (`commercial_allowed = 0` across `source_registry`).
- **Local Antigravity IDE Workspace**: Set `C:\Users\Lenovo\.gemini\antigravity\scratch\deenflow-ai` as the active IDE workspace if continuing local development on Windows.
