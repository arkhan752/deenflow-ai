# DeenFlow AI — Production Test & Verification Report

**Test Report Date**: `2026-12-08`  
**Verified Commit on `main`**: `84c9498` (`84c9498de03e411009493b1667cf538f6afa94c1`)

---

## 1. Test Environment & Scope Disclosure

Tests were executed across two complementary environments:
1. **Local Windows Workstation (`C:\Users\Lenovo\.gemini\antigravity\scratch\deenflow-ai`)**:
   - External Linux system font directory `/usr/share/fonts` is absent on Windows; Python visual/render tests were verified both in raw Windows shell (showing exact font-missing skips where unmapped) AND with an explicit local harness binding local `Amiri-Regular.ttf`, `DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`, and `DejaVuSansMono.ttf` so every visual and RAQM test executed without skips (`0` skipped).
   - Live D1 & HTTP source fidelity was verified offline against an exported D1 snapshot (`d1_local_copy.sqlite`) and direct HTTPS fetch of Tanzil `data/tanzil/quran-uthmani.txt` (`LF` verified), QuranEnc (`31:18`), and HadeethEnc (`5497`).
2. **GitHub Actions Linux CI (`ubuntu-24.04`) + Live Cloudflare & Meta API**:
   - Executed directly on `main` commits `5414a4c`, `2195e88`, and `84c9498` with real `fonts-hosny-amiri`, `fonts-dejavu-core`, `p7zip-full`, live Cloudflare D1, live Workers AI, and live Meta Graph API (`v27.0`).

---

## 2. Automated Unit & Integration Suites (`TESTED`)

Re-run cleanly **after** final commit `84c9498`:

| Suite / Command | Result | Cases | Skips / Failures | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `node --test tests/*.mjs` | **PASS** | `50` | `0` failed / `0` skipped | Covers publisher claim/publish state machine, Unified Login transport, AI label enforcement, scheduler token trimming, HTTP 401/503 recovery, IST windows, release receipts |
| `unittest discover tests -p 'test_*.py'` (local fonts mapped) | **PASS** | `284` | `0` failed / `0` errors / `0` skipped | Covers all Phase 3–30 Python tests including `test_phase8_visual`, `test_premium_visual` (`31:18` compact panel), `test_phase15_review` (`PHASE15_LOCAL_LAYOUT_V3` order, `LIMITS["embedding"] >= 6`), `test_phase10_meta_reconcile`, `test_phase27_approved` (strict join check), `test_phase30_qa` |
| `verify_all_local.py` (`2026-12-09` D1 recovery sim) | **PASS** | `19` visual + E2E render | `0` failed | Rendered all 6 `1080x1350` JPEGs for `akhlaq-06` (`31:18` + `5497`), bytes `[109953, 237101, 192157, 172332, 163861, 191980]`, `notice_sha256: cecef9876d87d26d` |
| `phase27_certification.audit()` against `d1_local_copy.sqlite` | **PASS** | Snapshot audit | False-positive fixed | Confirmed `dynamic_live_post_count: 0`, `certified: false` (previously misreported `1`) |
| Dynamic `writers_batch4` render probe (`task-773`) | **VERIFIED** | 9 pairs tested | `6` PASS / `3` FAIL (`footnotes` overflow) | Excluded `49:12`, `4:135`, `5:2`; verified `26:80`/`5542`, `14:7`/`4568`, `64:13`/`3056`, `11:102`/`5811`, `31:12`/`6112`, `13:28`/`6211` render cleanly |

---

## 3. Live GitHub Actions CI & Production Runs (`PRODUCTION VERIFIED`)

| Workflow | Run ID | Commit | Outcome | Key Verified Evidence |
| :--- | :--- | :--- | :--- | :--- |
| `Phase 11 - Complete system regression` | `48009563226` | `84c9498` | **SUCCESS** | Full offline system regression on Ubuntu 24.04 |
| `Phase 9 - Production gate hardening` | `48009563251` | `84c9498` | **SUCCESS** | Admission/quota lock invariants validated with `LIMITS["embedding"] = 6` |
| `Phase 3 - Cloudflare foundation` | `48002592458` | `5414a4c` | **SUCCESS** | Live Worker `deenflow-phase3` & D1 schema checks |
| `Phase 8 - Visual rendering` | `48002592612` | `5414a4c` | **SUCCESS** | Ubuntu Amiri/DejaVu renderer & `test_premium_visual` passed |
| `Phase 10 - Supervised runtime` | `48002592444` | `5414a4c` | **SUCCESS** | Live supervised runtime assertions passed |
| `Phase 21 - Daily verified Instagram publication` | `48002592474` | `5414a4c` | **SUCCESS** | Release workflow syntax (`default: ""`) & non-publishing gates verified |
| `Phase 15 - Critic and one-shot private carousel` | `48002592475` | `5414a4c` | **SUCCESS** | Local layout recovery `PHASE15_LOCAL_LAYOUT_V3` (`log_id 317`) -> `ENCRYPTED_REVIEW_READY` (`log_id 318`), zero AI calls |
| `Phase 18 - Daily supervised semantic screen` | `48002782712` | `5414a4c` | **SUCCESS** | Screened `akhlaq-06` -> recorded `SCREEN_HOLD` (`0.737743`, `log_id 326`) |
| `Phase 29 - Source approval and evidence review` | `48002843654` | `5414a4c` | **SUCCESS** | Editorial shadow audit ran (`log_id 327–331`, all `HOLD`) |
| `Phase 22 - Daily reviewed release preparation` | `48002855163` | `5414a4c` | **SUCCESS** | Cleanly respected `SCREEN_HOLD` without invalid reservation |
| `Phase 27 - Bounded source discovery queue` | `48002592468` | `5414a4c` | **SUCCESS** | Provider evidence scan logged (`log_id 319–323`) |
| `Phase 27 - Dynamic real-source publication preflight` | `48002592402` | `5414a4c` | **SUCCESS** | Dynamic source stock check verified |
| `Phase 27 - Final source engine certification gate` | `48002592538` | `5414a4c` | **FAILURE** *(expected gate hold)* | `dynamic_live_post_count: 0`, `certified: false`; exit 1 confirms fixed SQL join |
| `Phase 30 - Autonomous quality assurance` | `48002592524` | `5414a4c` | **SUCCESS** | Full CI + `phase30_qa.py` + `phase10_meta_reconcile.py` **`matched: 4 / 4, mismatches: 0`** |
| `Phase 15 - Backup pool verification (-batch3)` | `48007552156` | `2195e88` | **FAILURE** *(semantic exhaustion)* | `-batch3` Workers AI embeddings saved (`log_id 333`); max cosines `0.677197–0.726339 >= 0.658876` |
| `Phase 15 - Backup pool verification (-batch4)` | `48009563351` | `84c9498` | **FAILURE** *(semantic exhaustion)* | `-batch4` Workers AI embeddings saved (`log_id 335`); `ibadat-05` max cosine `0.663564`, `huqooq-10` `0.69339 >= 0.658876` |
| `Phase 28 - Semantic benchmark and calibration` | `48010373677` | `84c9498` | **SUCCESS** | Completed **`40/40`** training pairs -> **`PHASE28_FROZEN_CALIBRATION: FROZEN`** (`log_id 342`), gated at `HOLD_INDEPENDENT_LABEL_REVIEW` (`0/60` holdout) |

---

## 4. Cloudflare & Endpoint Verification Status

- **`deenflow-release-scheduler`**: Deployed **v9** (`2026-12-08T06:26:04Z`), settings/bindings/schedules read back verified via Cloudflare API; **live HTTP `204` GitHub dispatch from cron tick remains DEPLOYED / NOT YET PRODUCTION VERIFIED** until the next cron (`09:52 UTC` / `15:22 IST`).
- **`deenflow-phase3` `/health`**: HTTP `200` (`{"service":"deenflow-phase3","mode":"DRY_RUN","publishing":false}`).
- **`deenflow-publisher`**: Cron invocation verified `success` at `2026-12-08T02:30:00Z`; public `workers.dev` route disabled (`1042`).
- **GitHub Pages**: `https://arkhan752.github.io/deenflow-ai/manifest/2026-12-08.json` HTTP `200 OK` (`1776` bytes).
