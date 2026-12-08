# DeenFlow AI — Remaining Tasks & Owner Checklist

Items below are ordered by production impact and intentionally **cannot** be completed autonomously without human review, credentials, or a future scheduled wall-clock tick.

---

## Priority 1 — Verify `deenflow-release-scheduler` v9 Dispatch Telemetry

- **Why**: Worker v9 (`worker/release_scheduler.mjs`, adding `.trim()` and HTTP error logging on `GITHUB_DISPATCH_TOKEN`) deployed at `2026-12-08T06:26:04Z`, after morning ticks had passed.
- **When**: After `09:52 UTC` (`15:22 IST`), `13:52 UTC` (`19:22 IST`), or `15:52 UTC` (`21:22 IST`) today (`2026-12-08`), plus `02:23–02:47 UTC` (`07:53–08:17 IST`) next morning.
- **Action**:
  1. Check GitHub Actions for `workflow_dispatch` runs of `phase14-generation.yml` / `phase21-pilot.yml` initiated shortly after the cron minute.
  2. Check Cloudflare Dashboard -> `Workers & Pages` -> `deenflow-release-scheduler` -> `Observability` / `Logs`:
     - If logs show `Dispatched ... HTTP 204`: **scheduler dispatch is confirmed**.
     - If logs show `GitHub dispatch failed: ... HTTP 401` / `403` / `404`: generate a fresh fine-grained GitHub PAT for `arkhan752/deenflow-ai` (`Actions: Read and write`, `Contents: Read`) and update `GITHUB_DISPATCH_TOKEN` in Cloudflare Worker Secrets **with zero spaces or newlines**.

---

## Priority 2 — Unblock `Phase 28` Semantic Threshold Calibration (`2026-12-09+`)

- **Why**: Against 4 historical `PUBLISHED` posts (`2026-12-05..08`), **26 out of 26** tested Roman Urdu candidates (`batch1..batch4`) plus `akhlaq-06` (`0.737743`) scored `>= 0.663564` on `@cf/baai/bge-m3`, failing the uncalibrated v1 threshold `0.658876`. Consequently `2026-12-09` holds at `NO_RENDERABLE_DISTINCT_BACKUP`.
- **Owner / Independent Reviewer Steps**:
  1. Conduct and record **`PHASE28_LABEL_REVIEW`** (independent human dataset review of `data/phase28_benchmark.json` per `docs/phase28-independent-review-request.md` and `config/phase28_semantic_policy.json`).
  2. Trigger `Phase 28 - Semantic benchmark and calibration` (`.github/workflows/phase28-semantic.yml`) until all **`60/60` holdout pairs** complete (up to 8 batches/day; `6` batches remaining on `2026-12-08`, remainder next UTC day).
  3. Notice an important empirical calibration observation from live D1 data: `phase28_benchmark.json` synthetic `P28-distinct-*` scores (`0.46–0.65`) yielded a frozen `review_threshold: 0.575`, whereas real `BGE-M3` cross-topic Roman Urdu posts (`ibadat-05` health vs `huqooq-04` orphans) score **`~0.64–0.69`**. Benchmark review should account for real domain cross-topic distribution vs duplicate pairs (`0.82–1.00`) before granting explicit **`v2` threshold approval** (`PENDING_EXPLICIT_V2_APPROVAL`).
  4. Re-run `Phase 15 - Critic and one-shot private carousel` after v2 approval to generate & reserve `2026-12-09` (`READY`).

---

## Priority 3 — Retire External ChatGPT Scheduled Tasks (Post-Verification Only)

- **Why**: Keep ChatGPT scheduled tasks temporarily as manual awareness fallback ONLY until autonomous cloud execution is observed clean.
- **When**: Only **after** both:
  - Priority 1 shows `deenflow-release-scheduler` v9 returning `HTTP 204` cleanly on live prep and release ticks, AND
  - At least one autonomous end-to-end daily release publishes via GitHub + Cloudflare while local workstation/phone are offline.
- **Action**: Open the ChatGPT web/mobile UI and delete/disable the 3 scheduled reminder tasks manually.

---

## Priority 4 — Certify Dynamic Pair Publication (`Phase 27`)

- Once Priority 2 unblocks semantic passage and a dynamically sourced Phase 27 approved pair publishes cleanly on Instagram (`dynamic_live_post_count >= 1`), run `.github/workflows/phase27-certification.yml` to verify `certified: true`.

---

## Priority 5 — Locked Future Extensions (Not Active / Blocked)

- **Instagram Audio / Music**: Not supported cleanly for static carousel API workflows and not authorized (`config` locked).
- **Facebook Page Auto-Posting**: Blocked (requires dedicated Facebook Page token + separate rights clearance).
- **Commercialization / Affiliate Links**: Blocked (`commercial_allowed = 0` across `source_registry`).
- **Local Antigravity IDE Workspace**: Set `C:\Users\Lenovo\.gemini\antigravity\scratch\deenflow-ai` as the active IDE workspace if continuing local development on Windows.
