# Production release gates — 4 December 2026 IST

Status: HOLD / dry-run, not production-ready. No automatic publication or paid upgrade authorized by this document.

## Verified
- Meta Unified Login account and available publishing quota: run 47288303930.
- Actual five image containers and one parent carousel FINISHED, unpublished: run 47287361818. No feed publication, media ID or feed crop proof.
- Full system offline regression run 47289149479: 165 Python + 35 Node = 200 tests, no failures.
- Private first Sabr candidate: run 47289327685 rendered five actual source slides to JPEG in RAM, all 1080 x 1350, exact evidence hashes and 1340-character caption with complete source credits. No source/image artifacts retained. Local placeholder background, not final FLUX design. Caption placement/source terms, visual inspection, independent review and real model critic remain pending.

## Blocking dependencies
1. Account-level AI analytics diagnostic run 47289363774 returned AI_ANALYTICS_PERMISSION_REQUIRED. Owner should create scoped Account > Account Analytics > Read token for relevant account and store as CLOUDFLARE_ANALYTICS_API_TOKEN in Actions secrets. Official guide https://developers.cloudflare.com/analytics/graphql-api/getting-started/authentication/api-token-auth/. No Global API Key, no token in chat. Analytics is sampled/delayed; successful diagnostic alone does not authorize inference. Need verify free-only account and conservative model bounds, durable admission and actual orchestration.
2. Independent review of config/phase12_first_review_draft.json, Quran 2:153, HadeethEnc 3298/Sahih Muslim 2999, source notices, exact source hashes and final images. Review by a qualified person; owner authorization is distinct from religious approval. Do not fabricate reviewer identity/decision or reuse rights. QuranEnc and HadeethEnc conditional reuse requires exact content, publisher, version, transcript notice, updates, no unauthorized alteration. Caption placement not yet approved.
3. Real generation still needs reviewed candidate/rights, actual writer and critic, semantic calibration, measured budget admission, production renderer and authenticated signed receipt issuer, immutable archive, deployment and private final visual review.
4. Actual publication: only one reviewed approved exact carousel after all source/media/authorization and idempotency gates. Store actual Instagram media ID and reconcile account feed and 4:5 crop; no automatic retry after ambiguous publish response. Do not publish synthetic samples to bypass release rules.
5. Supervised pilot: 0/14 real posts. Require distinct dates and media IDs, actual independent review, no unresolved incidents and verified crop. Then explicit owner approval for AUTO and verify first scheduled events. Until then keep DRY_RUN and no production writes.

Review links:
- https://quran.com/en/al-baqarah/153/tafsirs
- https://hadeethenc.com/en/browse/hadith/3298
- https://sunnah.com/muslim:2999
- https://quranenc.com/en/browse/urdu_junagarhi
- https://quranenc.com/en/home/about/conditions
- https://hadeethenc.com/en

All actual secrets remain server-side. Rotate any exposed Meta token and verify again before publication.
