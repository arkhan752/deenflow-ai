# DeenFlow AI — Security and Secrets Inventory

## 1. Secret Boundary Matrix (Names & Locations Only — Values Never Printed or Committed)

### GitHub Repository Actions Secrets (`arkhan752/deenflow-ai`)
| Secret Name | Consuming Workflows / Scripts | Privilege Scope |
| :--- | :--- | :--- |
| `CLOUDFLARE_ACCOUNT_ID` | Phase 3, 6, 9, 10, 14, 15, 18, 20, 21, 22, 26, 27, 28, 29, 30 | Target account identifier `d66116011eaff0f0eed9ae53870f784a` |
| `CLOUDFLARE_API_TOKEN` | Phase 3 deploy, Workers AI inference (`phase9_live_budget.py`) | Workers Scripts & Workers AI run access |
| `CLOUDFLARE_D1_API_TOKEN` | All D1-connected workflows (`phase6_seed_d1.py`, `phase30_qa.py`, `phase10_meta_reconcile.py`) | D1 database `d32741aa-85de-4d70-9db0-bbe4f46c5b79` query/write access |
| `CLOUDFLARE_ANALYTICS_API_TOKEN` | `phase9_quota_probe.py` (Workers AI neuron measurement) | Read-only GraphQL account analytics |
| `DEENFLOW_REVIEW_PASSWORD` | `phase15_review.py` -> `phase9_review_bundle.py` (encrypted `7z` review package) | Symmetric archive key (`32–128` chars) for pre-screen review artifacts |
| `META_ACCESS_TOKEN` | `phase21-pilot.yml`, `phase9-10-health.yml`, `phase30-autonomous-qa.yml` (`phase10_meta_reconcile.py`) | Meta Graph `v27.0` (`graph.facebook.com`, Unified Login) publish & read-only media reconciliation |
| `META_APP_ID` / `META_APP_SECRET` | `phase9-10-health.yml` / `phase21-pilot.yml` | Token inspection / receipt signing / Meta preflight |
| `DEENFLOW_RELEASE_SIGNING_KEY` | `phase20` / `phase21` release receipt HMAC verification | Prevents replay or cross-date tampering of `READY` receipts |

### Cloudflare Worker Bindings & Secrets (`d66116011eaff0f0eed9ae53870f784a`)
| Worker | Binding / Secret Name | Type | Notes |
| :--- | :--- | :--- | :--- |
| `deenflow-release-scheduler` | `DB` | D1 Binding | `d32741aa-85de-4d70-9db0-bbe4f46c5b79` |
| `deenflow-release-scheduler` | `GITHUB_DISPATCH_TOKEN` | `secret_text` | Set in Cloudflare Dashboard/API (NOT in GitHub Actions Secrets). Requires fine-grained PAT on `arkhan752/deenflow-ai` with `Actions: Read and write` and `Contents: Read`. **Must contain zero leading/trailing newlines** (Worker v9+ `.trim()`s defensively and v10 uses `redirect: "manual"`). |
| `deenflow-phase3` | `DB` + auth secret | D1 + `secret_text` | Read-only public `/health`; internal routes require authenticated token |
| `deenflow-publisher` | `DB` + Meta / signing secrets | D1 + `secret_text` | `workers.dev` disabled; runs via Cloudflare runtime / supervised triggers |

## 2. Cryptographic & Integrity Controls

1. **Manifest & Media Immutability**: `phase21_publish.mjs` verifies exact `manifest_sha256`, HTTPS URL pinning (`arkhan752.github.io/deenflow-ai/`), byte bounds (`<= 512 KB` / slide), image dimensions (`1080x1350`), and JPEG header validation before claiming `PUBLISHING`.
2. **Sacred Source Checksums**: `quran_arabic_sha256`, `quran_urdu_sha256`, `hadith_urdu_sha256`, `notice_sha256`, and `data/tanzil/quran-uthmani.txt` SHA-256 are re-verified across `Phase 14` -> `Phase 15` (`visual/renderer.py` span SHA-256 check) -> `Phase 22` -> `Phase 27` -> `Phase 30`.
3. **AI Prompt Injection & Exfiltration Prevention**:
   - No live religious source prose is sent to `writer` or `image` generation models (`source_text_to_ai: false` on writer/image paths).
   - `phase10_meta_reconcile.py` sends bearer token only via HTTP `Authorization` header (never URL query parameters), disables redirects (`NoRedirect`), validates Graph host/version strictly against `config/publisher_config.json`, and prints zero tokens or sacred prose.
4. **Repository Access Hygiene**:
   - Workflows run with least privilege (`permissions: contents: read` except dedicated GitHub Pages commit steps).
   - Automated `.gitattributes` preserves LF endings across Windows/Linux development environments so cryptographic file hashes remain invariant.

## 3. Token Rotation & Renewal Cadence

- **Meta Access Token**: Checked daily at `08:40 IST` (`.github/workflows/phase9-10-health.yml`). Rotate cleanly before 60-day expiry or on any Meta permission scope warning; re-verify with `python3 scripts/phase10_meta_reconcile.py` via `Phase 30`.
- **GitHub Dispatch PAT (`GITHUB_DISPATCH_TOKEN`)**: Stored **exclusively** on Cloudflare Worker `deenflow-release-scheduler`. Rotate cleanly in Cloudflare Dashboard -> `Workers & Pages` -> `deenflow-release-scheduler` -> `Settings` -> `Variables and Secrets` before expiration, preserving `DB` and `observability` bindings. Never commit to `.env`, git history, or artifact logs.
