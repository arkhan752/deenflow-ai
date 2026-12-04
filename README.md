# Phase 10 update (4 December 2026)

Publisher protocol, D1 state adapter and dry-run cron deployment workflow prepared. 168 offline tests passed; real Meta connection missing both credentials, live publishing disabled. Phase 9 Sabr candidate sources verified privately; flexible text layout partly passed, full footnotes/reference and trusted approvals remain HOLD. [Current Phase 10 report](docs/phase10-setup.md) supersedes earlier status.

# Active update: VERBATIM_URDU (4 December 2026)

Original Arabic/Urdu evidence is unchanged; original commentary remains Roman Urdu. No mandatory Romanization, no monetization, no publishing yet. [Current acceptance report](docs/verbatim-mode-audit.md) supersedes historical status below. Verified source retrieval and QuranEnc CSV transcript notice, Hadith edition sample, D1 and AI connectivity. Phase 6 small held-out semantic screening passed; full-post calibration remains HOLD. Phase 7 writer and independent critic passed live synthetic editorial testing (135 offline tests passed). Phase 8 renderer produced and verified five synthetic 1080x1350 JPEGs; 13 visual tests passed and all 69 Tanzil source codepoints covered by Amiri. Live FLUX background and five synthetic visual previews passed (run 47273597072); public synthetic HTTPS hosting passed (run 47274234242); real rendering remains pending. Phase 9 scheduled dry-run planning and dated synthetic Pages/D1 test reservation passed (run 47276133198); Git-backed synthetic archive, current official source checks and offline transactional reservation/budget tests passed (runs 47277068702 and 47277439036). Real content approval and live production reservation remain HOLD. [Phase 9 report](docs/phase9-setup.md). [Phase 8 report](docs/phase8-setup.md). [Phase 7 technical report](docs/phase7-setup.md) records current scope and remaining launch gates.

# DeenFlow AI

> वर्तमान स्थिति: Phase 9 scheduled dry-run planning and live synthetic HTTPS/reservation verified; Phase 8 live FLUX and synthetic renderer verified. **DRY_RUN** / production publishing disabled. Real religious editorial acceptance, full-post calibration, reviewed relationships and reservation integration pending. यह repository अभी पूर्ण automation application नहीं है।

DeenFlow AI एक cloud-based Islamic educational Instagram content system है। लक्ष्य है रोज़ाना पाँच 1080 × 1350 JPEG slides और Roman Urdu caption तैयार करना, verified Qur'an/Hadith evidence के साथ। Laptop बंद रहने पर भी cloud workflow चल सकेगा, जब बाद के phases complete होंगे।

## Architecture (planned, zero-cost-first)

- GitHub Actions: standard public Ubuntu runner; शाम 18:47 IST (13:17 UTC) पर अगले दिन का content तैयार करना।
- Cloudflare Workers AI: GPT-OSS-20B writing, Llama 4 Scout editorial review, FLUX.1 Schnell background; shared free quota, no paid fallback.
- Cloudflare D1: topics, source approvals, unique references, reservations, post history, audit logs.
- Python + Pillow: text-safe five-slide rendering and layout checks.
- GitHub Pages: approved public JPEG assets and manifests only. No private data or secrets.
- Cloudflare Worker Cron: सुबह 08:00 IST (02:30 UTC) पर approved carousel को official Instagram Login API से publish करना।
- Tanzil: verbatim Arabic Quran with required attribution. QuranEnc/HadeethEnc and alternatives are candidates subject to edition-specific rights and evidence.

AI connectivity, D1 schema, GitHub Pages और DRY_RUN Worker की live verification सफल है। Synthetic content generation/rendering और daily dry-run planning implemented और tested हैं। Real end-to-end generation, production READY reservations और Instagram publishing अभी enabled नहीं हैं। Free limits और provider terms deployment पर recheck करें; limit या failure पर stop करें, paid upgrade न करें।

## Permanent content rules (Roman Urdu)

- Quran ka Arabic matn bilkul asli rahe; koi tabdeeli ya AI rewrite nahin.
- Sirf haqooq ki wazeh ijazat wali Urdu translation ya Roman Urdu edition istemal karein; transliteration mein alfaaz aur maani na badlein.
- Hadith ka sahih darja aur poora hawala mustanad source se verify ho; AI khud grading na kare.
- Paanch slides: mauzu, Quran ki daleel, Sahih Hadith, dono ka mustanad rabt, rozmarrah amal.
- Wazahat aur caption asaan Roman Urdu mein hon; be-daleel tafsir, fatwa ya ghair-musaddaqa baat publish na ho.
- Duplicate Ayah/Hadith aur unclear rights par post rok dein. Pehle 14 successful supervised posts aur tamam launch checks zaroori hain.

Canonical policies: [master_rules.md](config/master_rules.md), [master_rules.json](config/master_rules.json), [source_policy.md](config/source_policy.md), [rights registry](config/source_rights_registry.json). No source rights are inferred from API access.

## Environment variables (future phases)

| Variable | Where to configure | Purpose |
|---|---|---|
| CLOUDFLARE_ACCOUNT_ID | GitHub Actions secrets | Cloudflare account |
| CLOUDFLARE_API_TOKEN | GitHub Actions secrets | Least-privilege Workers AI access |
| WORKER_URL | GitHub Actions secret or non-sensitive variable | Authenticated Worker base URL |
| INTERNAL_APP_SECRET | GitHub Actions and Worker secrets | Authenticate internal API |
| META_ACCESS_TOKEN | Worker secret | Instagram publishing authorization |
| META_IG_USER_ID | Worker secret | Authorized Instagram account ID |
| QURAN_CLIENT_ID | GitHub Actions secrets, optional | Quran Foundation OAuth only if enabled |
| QURAN_CLIENT_SECRET | GitHub Actions secrets, optional | Quran Foundation OAuth only if enabled |
| PUBLISH_MODE | Worker configuration | DRY_RUN initially; SUPERVISED/AUTO require explicit approval |
| GITHUB_TOKEN | GitHub-generated per workflow | Scope to job permissions; do not create manually |

D1 database binding will be configured in Phase 3; never commit keys or put them in public logs, Pages assets or prompts. Rotate exposed credentials. Keep private source approval evidence outside this public repository.

## Phase 2 test

1. Repository Settings → Actions → General: allow official GitHub Actions. Keep default token read-only; deployment job explicitly grants pages: write and id-token: write.
2. Settings → Pages → Build and deployment → Source: GitHub Actions.
3. Actions → Phase 2 — Infrastructure check → Run workflow → main. Enable deploy_pages only to publish the non-religious test page.
4. Verify both validate and deploy jobs succeed; then open https://arkhan752.github.io/deenflow-ai/ and look for PHASE2_HOSTING_OK. A successful test does not authorize religious content or Instagram publication.

Workflow: [.github/workflows/phase2-foundation.yml](.github/workflows/phase2-foundation.yml). Only site/index.html enters the current Pages artifact. The workflow also runs for a main-branch change to its own file or the smoke-test page; no schedule, no external credentials, no Instagram calls.

## Stop and troubleshoot

- To stop the infrastructure workflow, Actions → select workflow → Disable workflow. Pages hosting can be unpublished in Settings → Pages.
- Future production: set PUBLISH_MODE=DRY_RUN and disable the publishing Cron if needed; reconcile uncertain publishes before retrying. Never bypass rights gates.
- If workflow does not run, check Actions permissions, main branch, and manual Run workflow.
- If deploy fails, inspect Actions logs and confirm Pages source and github-pages environment restrictions.
- If HTTP 404, verify deployment completion and expected Pages path. Never claim success based on a commit alone.
- API authentication, quota and licensing failures: stop and log, never use paid fallback or unapproved data.

## Project status

Phase 1 policy files and source registry committed. Source permissions remain pending. Phase 2 Pages and HTTPS tests passed. Phase 3 AI, D1 and DRY_RUN Worker live verification passed. See [Phase 3 setup and closure](docs/phase3-setup.md). Phase 4 research connectors and live sample tests passed; translation-rights acceptance remains pending. See [Phase 4 verification and setup](docs/phase4-setup.md). Phase 5 software foundation tested (23 synthetic checks); actual mapping and human review acceptance pending. See [Phase 5 setup](docs/phase5-setup.md). Phase 6 topic engine and 50-topic live D1 seed verified; semantic calibration and production integration pending. See [Phase 6 setup](docs/phase6-setup.md). Phase 7–11 pending. This project has no repository-wide license at present; third-party content is subject to its own verified terms.
