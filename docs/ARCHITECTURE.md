# DeenFlow AI — System Architecture

## 1. Design Principles and Invariants

- **Zero Monthly Operating Cost (₹0 / month)**: Built exclusively on GitHub (public repository + GitHub Actions free Linux runners + GitHub Pages public media hosting) and Cloudflare Workers Free Plan + D1 + Workers AI (`7,500` upper-bound daily app neuron cap against Cloudflare's `10,000`/day free tier).
- **Verbatim Sacred Source Integrity (`VERBATIM_URDU` Mode)**:
  - Qur'an Arabic text loads from version-pinned local Tanzil (`tanzil-uthmani-1.1`, `data/tanzil/quran-uthmani.txt`) verified by SHA-256 on every render (`TANZIL_FILE_HASH`).
  - Qur'an Urdu translation and footnotes load verbatim from QuranEnc (`quranenc-urdu-junagarhi-1.1.3`).
  - Sahih Hadith Urdu text, reference, and grade load verbatim from HadeethEnc (`hadeethenc-urdu-v1.36.0`).
  - AI models (`writer`, `critic`) **never** supply, normalize, paraphrase, truncate, or transliterate sacred texts; only short Roman Urdu educational framing is model-generated.
- **No Unreviewed Autonomous Authority Expansion**:
  - Commercial monetization, affiliate links, Instagram Reels audio API, and Facebook Page cross-posting remain hard-blocked (`commercial_allowed=0`, rights registry gates, config policy gates).
  - Daily autonomous semantic deduplication threshold is set to the owner-approved `0.76` (`supervised_policy.autonomous_review_threshold` in `config/topic_engine_config.json`, preserving `0.82` hard reject, `hybrid_semantic` concept-overlap holds, and `0.658876` legacy benchmark baseline), while Phase 28 formal holdout evaluation (`40/60`) finishes its remaining batches.

## 2. Core Components

```text
+-------------------------------------------------------------------------+
|                    CLOUDFLARE RELEASE SCHEDULER                         |
| Worker: deenflow-release-scheduler (Cron: 23,30,47 2 * * *,             |
|         30 3,4,5 * * *, 52 9,13,15 * * * UTC -> IST schedule)           |
| Reads D1 posts/reservations -> dispatches GitHub workflow_dispatch       |
+--------------------+---------------------------------+------------------+
                     |                                 |
                     v                                 v
+-----------------------------------+   +---------------------------------+
|  NEXT-DAY PREPARATION PIPELINE    |   |  DAILY PUBLICATION PIPELINE     |
|  1. Phase 14: Topic & draft gen   |   |  Phase 21 / Phase 10 Runtime    |
|  2. Phase 15: Critic + 6-slide    |   |  - Reads READY + reservation    |
|     Pillow/RAQM render (+local    |   |  - Pre-flight Meta token & D1   |
|     layout/backup pool recovery)  |   |  - Publishes 6-slide carousel   |
|  3. Phase 18: Semantic screen     |   |    via graph.facebook.com v27.0 |
|  4. Phase 19: GitHub Pages host   |   |  - Applies AI generated label   |
|  5. Phase 20/22: D1 READY reserve |   |  - Records PUBLISHED + media ID |
+--------------------+--------------+   +----------------+----------------+
                     |                                   |
                     +-----------------+-----------------+
                                       v
+-------------------------------------------------------------------------+
|                   CLOUDFLARE D1 DATABASE (deenflow)                     |
| ID: d32741aa-85de-4d70-9db0-bbe4f46c5b79                                |
| Tables: posts, reservations, topics, source_registry, execution_logs,   |
|         used_ayahs, used_hadiths, hadith_alias_registry,                |
|         post_topic_metadata                                             |
+-------------------------------------------------------------------------+
                                       ^
                                       |
+-------------------------------------------------------------------------+
|                   READ-ONLY MONITORING & QA PIPELINE                    |
| - Worker: deenflow-phase3 (/health DRY_RUN status API)                |
| - Worker: deenflow-publisher (cron-only Meta publisher runtime)         |
| - Phase 9-10 Health: Meta token preflight & health audit (08:40 IST)    |
| - Phase 26 Ops Audit, Phase 27 Certification, Phase 28 Calibration,     |
|   Phase 29 Source Approval, Phase 30 Autonomous QA + Meta Reconcile     |
+-------------------------------------------------------------------------+
```

## 3. Infrastructure Inventory

| Layer | Resource | Identifier / Endpoint | Purpose |
| :--- | :--- | :--- | :--- |
| Source & CI | GitHub Repository | `arkhan752/deenflow-ai` (ID `1481802077`, branch `main`) | Code, tests, GitHub Actions, GitHub Pages |
| Public Hosting | GitHub Pages | `https://arkhan752.github.io/deenflow-ai/` | Public slide JPEGs (`site/media/<date>/`) & manifests (`site/manifest/<date>.json`) |
| Database | Cloudflare D1 | `d32741aa-85de-4d70-9db0-bbe4f46c5b79` | Authoritative release ledger, AI admission tickets, source locks, logs |
| Worker 1 | `deenflow-phase3` | `https://deenflow-phase3.arkhan752a.workers.dev` | Read-only `/health` status, D1 schema & reservation inspection |
| Worker 2 | `deenflow-publisher` | Cloudflare Cron (`workers.dev` disabled) | Supervised Meta Graph publisher runtime |
| Worker 3 | `deenflow-release-scheduler` | Cloudflare Cron (`workers.dev` disabled, v10) | Primary IST scheduler triggering `phase14-generation.yml` and `phase21-pilot.yml` |
| Workers AI | `@cf/openai/gpt-oss-20b` | `writer`, `source_review` roles | Bounded JSON Roman Urdu draft writer |
| Workers AI | `@cf/meta/llama-4-scout-17b-16e-instruct` | `critic`, `backup_critic`, `source_review_critic` | Schema-locked editorial safety critic |
| Workers AI | `@cf/baai/bge-m3` | `embedding`, `semantic_calibration` (1024-D) | Cosine similarity semantic duplicate screening |
| Workers AI | `@cf/black-forest-labs/flux-1-schnell` | `image` | Single non-text Islamic geometric background image per date |
| Visual Renderer | `visual/renderer.py` + `visual/premium.py` | Pillow + LibreRaqm (`Amiri` + `DejaVu`), `1080x1350` JPEG | Renders 6 slides (`Intro`, `Quran`, `Hadith` with canonical collection ref on `2026-12-10+`, `Understanding`, `Actions`, `Source Notices`) |
| Social Publisher | `scripts/phase21_publish.mjs` | Meta Graph API `v27.0` (`graph.facebook.com`, Unified Login) | Creates 6 child containers + 1 `CAROUSEL` parent + verifies `AI generated` label |

## 4. Pipeline Flow & State Machine

1. **Daily Topic & Draft Generation (`Phase 14`)**:
   - Triggered at `15:22`, `19:22`, `21:22 IST` via `deenflow-release-scheduler` + backup GitHub cron.
   - Selects eligible topic via `topics/topic_engine.py` enforcing cooldowns, category balance, and unused Qur'an/Hadith seeds or Phase 27 approved pairs.
   - Generates `writer` prose (`PHASE14_PRIVATE_GENERATION`) under atomic AI admission lock (`PHASE9_AI_ADMISSION`).
2. **Critic, Background, & Fixed-Layout Carousel Rendering (`Phase 15`)**:
   - Evaluates deterministic `PHASE15_LOCAL_LAYOUT_V3` compact panel recovery *before* invoking `daily_backup.prepare()` when prior `PHASE15_RENDER` stopped on deterministic `layout_overflow(...)` with zero local layout recovery attempt.
   - If still held on `SCREEN_HOLD` or unrecoverable layout overflow, `daily_backup.prepare()` searches disjoint backup pools:
     - `BACKUP-<date>-<hash16>` (fallback batch 1, up to 8 candidates)
     - `...-batch2` (fallback batch 2, up to 8 candidates)
     - `...-batch3` (`dynamic_backup_pool` from `config/dynamic_backup_writers.json` `writers`)
     - `...-batch4` (`dynamic_backup_pool` from `config/dynamic_backup_writers.json` `writers_batch4`)
   - Produces 6 `1080x1350` JPEGs (`<= 512 KB`), verifies byte-level SHA-256 checksums of sacred spans, and encrypts the private review bundle (`phase15-review-encrypted.7z`).
3. **Semantic Screen, Hosting & Reservation (`Phase 18` -> `Phase 19` -> `Phase 20`/`22`)**:
   - `Phase 18` checks hybrid lexical concept overlap (`editorial`) + BGE-M3 cosine similarity against all `PUBLISHED` posts in `post_topic_metadata`.
   - On `SCREEN_PASS`, `Phase 19` publishes slides + manifest to GitHub Pages, and `Phase 20`/`22` atomically create the `READY` post row and `reservations` lock for `tomorrow` (IST).
4. **Autonomous Daily Publication (`Phase 21` + `deenflow-release-scheduler`)**:
   - At `07:53 IST` (warmup), `08:00 IST`, `08:17 IST`, `09:00 IST`, `10:00 IST`, `11:00 IST` (`23,30,47 2 * * *` and `30 3,4,5 * * *` UTC), `deenflow-release-scheduler` queries D1 for an unblocked `READY` + `reservations` entry matching today's IST date and dispatches `phase21-pilot.yml`.
   - `phase21_publish.mjs` verifies signed manifest SHA-256, fetches public GitHub Pages images within byte/dimension limits, claims atomic `PUBLISHING` state, publishes containers on Meta Graph `v27.0`, reads back native AI label status, and commits `PUBLISHED` + `used_ayahs` + `used_hadiths` + `post_topic_metadata`.
5. **Independent Verification & Audit (`Phase 27`–`Phase 30`)**:
   - `Phase 30` (`phase30_qa.py` + `phase10_meta_reconcile.py`) runs isolated unit/fault-injection tests plus read-only live checks on D1 integrity, AI admission limits, Phase 28/29 readiness, and live Meta Graph reconciliation of every `PUBLISHED` post ID.
