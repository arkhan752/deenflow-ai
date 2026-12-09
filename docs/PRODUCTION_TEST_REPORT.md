# DeenFlow AI — Production Test & Verification Report

**Test Report Date**: `2026-12-09`  
**Verified Commit on `main`**: `0b327ac` (`0b327acb12bebf90b0a2cf6b740d60206266dd53`, code commit `f630fce`)

---

## 1. Test Environment & Scope Disclosure

Tests were executed across two complementary environments:
1. **Local Windows Workstation (`C:\Users\Lenovo\.gemini\antigravity\scratch\deenflow-ai`)**:
   - External Linux system font directory `/usr/share/fonts` is absent on Windows; Python visual/render tests ran cleanly via an explicit local font shim mapping `Amiri-Regular.ttf`, `DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`, `DejaVuSansMono.ttf`, and `DejaVuSerif-Bold.ttf` (`0` skipped). Notice-slide Slide 6 font lookup falls back safely in isolated test helpers on Windows while testing native Linux font paths on Ubuntu CI.
2. **GitHub Actions Linux CI (`ubuntu-24.04`) + Live Cloudflare & Meta API**:
   - Executed directly on `main` (`f630fce` / `0b327ac`) with real `fonts-hosny-amiri`, `fonts-dejavu-core`, `p7zip-full`, live Cloudflare D1, live Workers AI, GitHub Pages, and live Meta Graph API (`v27.0`).

---

## 2. Automated Unit & Integration Suites (`TESTED`)

Verified cleanly **after** all final code edits (`f630fce` / `0b327ac`):

| Suite / Command | Result | Cases | Skips / Failures | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `node --test tests/test_*.mjs` (Ubuntu CI `48239957149` + local) | **PASS** | `50` | `0` failed / `0` skipped | Covers publisher claim/publish state machine, Unified Login transport, AI label enforcement, `redirect: "manual"` + `3xx` error handling in `release_scheduler.mjs`, HTTP 401/503 recovery, IST windows, release receipts |
| `python3 -m unittest discover -s tests -p 'test_*.py' -v` (`48239957149` + local) | **PASS** | `292` | `0` failed / `0` errors / `0` skipped | Includes new tests: `test_autonomous_thresholds.py` (`daily_thresholds()` `0.76`, cached `SCREEN_HOLD` vector reuse), `test_slide3_canonical_ref.py` (`2026-12-10+` canonical Slide 3 ref + whole-panel fit), `test_phase10_meta_reconcile.py` (audited pre-`2026-12-09` baselines vs strict `2026-12-09+`), `test_caption_format.py`, `test_notice_slide.py`, `test_phase22_daily_release.py` |
| `python3 visual/font_audit.py` + `phase9_archive.py verify` + `phase11_gate.py` (`48239957149`) | **PASS** | CI gates | `0` failed | `PHASE8_TANZIL_CMAP` (`69` unique codepoints, `missing: []`), `PHASE9_ARCHIVE_READBACK_PASS`, `PHASE11_FIXTURE_PASS` |

---

## 3. Live GitHub Actions CI & Production Runs (`PRODUCTION VERIFIED`)

| Workflow | Run ID | Commit | Outcome | Key Verified Evidence |
| :--- | :--- | :--- | :--- | :--- |
| `Phase 15` (`alternate`) + `Phase 18` + `Phase 22` (overnight autonomous chain) | `48204990683` -> `48205070536` -> `48205113926` (`2026-12-09T01:27–01:28Z` / `00:22–00:24Z` D1) | `f630fce` | **SUCCESS** | `akhlaq-08` overflowed `footnotes` (`log_id 375`) -> local layout recovery -> bounded alternate **`akhlaq-10`** (`Quran 50:18 \| Sahih Muslim 47`, Slide 3 `Sahih Muslim 47 \| HadeethEnc 5437`) -> `Phase 18` `SCREEN_PASS` (`0.76`, `log_id 394`) -> `Phase 22` deployed GitHub Pages (`0b327ac`) and marked **`SUPERVISED-2026-12-10-AKHLAQ-10`** **`READY`** (`log_id 395`) |
| `Phase 28 - Independent semantic shadow calibration` | `48156739807`, `48237777228`, `48238333312` | `f630fce` / `0b327ac` | **SUCCESS** | With `OWNER_ATTESTED` `PHASE28_LABEL_REVIEW` (`log_id 376`), holdout progressed `0/60 -> 8/60 -> 24/60 -> 40/60` within free `8/day` quota (`20/60` remaining) |
| `Phase 28 - Quota-free live semantic readiness audit` | `48239964626` | `0b327ac` | **SUCCESS** | Replayed all stored comparisons and new `2026-12-10` live snapshot cleanly (`0` AI calls) |
| `Phase 21 - Daily verified Instagram publication` (`publish=false`, `release_date=2026-12-10`) | `48239970732` | `0b327ac` | **SUCCESS** | `28/28` Node tests, **`PILOT READ_ONLY_PREFLIGHT_PASS 2026-12-10`**, **`PILOT META_READ_ONLY_PASS`** (`scoped_automatic_release_enabled: true`, `unresolved: 0`) |
| `Phase 30 - Autonomous quality assurance` | `48239957149` | `0b327ac` | **SUCCESS** | `292/292` Python + `50/50` Node CI tests; `phase30_qa.py` **`status: PASS`** (all 5 checks PASS, `2026-12-10 READY` verified across all `10` gates); `phase10_meta_reconcile.py` **`matched: 4 / 4, mismatches: 0`** |
| `Phase 26 - Production readiness watch` | `48218079862` | `0b327ac` | **SUCCESS** | Automated morning readiness watch passed |
| `Phase 27 - Final source engine certification gate` | `48086843542` | `c626a4d` | **FAILURE** *(expected gate hold)* | `dynamic_live_post_count: 0`, `certified: false`; prerequisites all `true` (`19` dynamic pairs, `29` unused stock) |

---

## 4. Cloudflare & Endpoint Verification Status

- **`deenflow-release-scheduler`**: Deployed **v10** (`da3b35f3-19f5-4bd1-9ce2-802e5927226f`, `2026-12-08T18:21:13Z`) with `redirect: "manual"`. Settings/bindings (`DB` + `GITHUB_DISPATCH_TOKEN`) and all 3 cron schedules verified via Cloudflare API; morning `2026-12-09` ticks ran with 0 errors (`status.ready == 0`). **Live `HTTP 204` GitHub dispatch awaits `09:52 UTC` (`15:22 IST`) today (`2026-12-09`).**
- **GitHub Pages**: `site/manifest/2026-12-10.json` and `site/media/2026-12-10/slide-1..6.jpg` live & verified by `phase21-pilot.py` and `phase30_qa.py` (`verified_gate_count: 10`).
