# Phase 4 — Quran and Hadith Research Integration
Status: technical live research PASS; production approval BLOCKED. No Instagram posts or transliteration.

## 4.1 Tanzil original Arabic
Official Uthmani v1.1 export, numbered text, original file preserved with copyright notice. The import independently retrieved the same bytes twice; SHA-256 is a locally computed integrity pin, not a publisher-signed hash. 114 surahs and 6,236 consecutive Ayah IDs verified; every Arabic string has its own SHA-256. The file is stored at data/tanzil/quran-uthmani.txt and the manifest at data/tanzil/manifest.json. The hash is pinned in config/source_config.json and recorded in config/source_rights_registry.json. Any version/hash change stops for review; no normalization or automatic replacement. Source attribution: Tanzil Project, https://tanzil.net. License: https://tanzil.net/docs/Text_License. Official download: https://tanzil.net/pub/download/index.php . Monitor official updates before a release.
 
## 4.2 QuranEnc Urdu candidate
Public research-only live catalog and Ayah 1:1 retrieval passed. Candidate key urdu_junagarhi, version 1.1.3, last_update 1755085049 (source value). Candidate metadata is NOT an approved edition record. QuranEnc terms prohibit alteration and require source/publisher/version notices. Roman Urdu and social media permissions are pending; no translation text was persisted or logged. The rights gate requires an edition-specific reviewed record and matching source-rights registry entry before release. Official API https://quranenc.com/en/home/api/ . Current documentation identifies the catalog wrapper translations; the first run failed because the English page documented a bare list, then the connector was corrected and live retest passed.
 
## 4.3 HadeethEnc
Official languages, Arabic and Urdu individual record endpoints. Test ID 2962: requested and returned IDs matched, Arabic and Urdu text fields present, reference and attribution present, canonical grade passed exact whitelist. Payload hashes and retrieval timestamps are calculated by the connector for in-memory records. The response does not establish a pinned translation edition or its reuse rights. No religious text was stored in GitHub logs or the database. Official docs https://github.com/islamhouse-dev/hadith-api . Terms https://hadeethenc.com/en .
 
## 4.4 Sahih gate
Exact canonical Arabic source value صحيح only; missing, non-Sahih, mixed or punctuation variants are rejected. Official example uses صحيح. but actual test record returned the exact approved value, so policy was not broadened. Urdu locale grade conflicts rejected. Reference present is not a claim that every individual book number or alternate canonical ID is independently verified. No model-generated grading. 
   
## 4.5 API tests
First live workflow https://github.com/arkhan752/deenflow-ai/actions/runs/47179370359 : Tanzil and HadeethEnc passed, QuranEnc catalog-envelope mismatch. Final live workflow https://github.com/arkhan752/deenflow-ai/actions/runs/47179614710 : all three jobs successful; 17 offline tests passed, cached Tanzil 1:1 lookup PASS, QuranEnc candidate Ayah research PASS, HadeethEnc ID/grade/reference PASS. Both rights gates blocked. Full Step 4.5 production acceptance remains pending until all permissions and edition evidence are confirmed. Only metadata and licensed unmodified Tanzil text are persisted in GitHub; D1 source registry seeding and production records are not part of this run.
 
## Optional Quran Foundation connector
OAuth2 client_credentials backend path implemented with current prelive/production hosts and scoped access; defaults to prelive, limited to Surahs 1–2. Not live-tested and not enabled. Use optional QURAN_CLIENT_ID / QURAN_CLIENT_SECRET only in server environment, never in logs; QF_CONTENT_SCOPE must be the approved content or content.quran.read scope. API https://api-docs.quran.com/docs/quickstart/manual-authentication/ . Not a substitute for Tanzil or proof of reuse rights.
 
## Operations
Run offline: python3 -m unittest discover -s tests -p 'test_phase4_*.py' -v . Use PYTHONPATH=research python3 -c 'from quran_source import ayah; assert ayah(1,1)["id"]=="1:1"' for cached source validation. Run Phase 4 - Islamic source verification manually on main for external API checks. Pushes run offline validation only; no recurring downloads, no secrets, no Cloudflare AI calls, no production posting. Network code uses HTTPS, bounded retries for temporary failures, no redirects or scraping. No new package dependencies.
 
## Remaining acceptance gates
QuranEnc written permission (or separately verified alternative), HadeethEnc written permission and exact version/edition evidence (or separately verified alternative), source attribution records and human review. The HadeethEnc contact draft remains unsubmitted; no incoming QuranEnc/HadeethEnc response found in the mailbox search on 4 December 2026 IST. Do not treat connectivity as rights approval. Phase 5 can be developed with private synthetic fixtures only while rights are pending.
