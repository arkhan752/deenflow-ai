# Active amendment — 5 December 2026: public terms route

Conditional unchanged non-commercial republication under the published terms is documented in config/phase17_public_terms.json. A separate provider reply is not required for that scope. Full notices must remain in the same post; linked-only placement is not authorized. Source conversion, monetization, and live release without exact per-post checks remain prohibited. Earlier permission-request language below is historical for broader rights, not a new requirement for the unchanged scope.

# Active policy amendment — 4 December 2026 IST

Owner-directed VERBATIM_URDU mode supersedes earlier mandatory Roman Urdu transliteration provisions. Slides 2 and 3 reproduce complete selected source records in their original Arabic/Urdu scripts, without rewriting, shortening, normalization or transliteration. Roman Urdu remains the language for original introductions, explanations, applications, captions and labels. Source fields, footnotes, attribution, version and provider notices must remain attached. No commercial/affiliate promotion. Existing public republication terms are conditional; do not confuse them with unrestricted rights. Roman conversion candidates and dictionary workflow are inactive, not approved. All publication remains DRY_RUN; rendering, source notices and editorial review gates still apply. See config/verbatim_evidence.json and docs/verbatim-mode-audit.md for the active scope and verified status.

# DeenFlow AI — Source Policy v1.1
Review date: 2026-12-03 | Status: RIGHTS_PENDING | Production publishing: disabled

## Source registry and acceptance

| Source | Scope | Status | Conditions |
|---|---|---|---|
| Tanzil | Original Arabic Quran | CONDITIONAL | Verbatim only, preserve notice, attribute and link, record version and checksum |
| QuranEnc | Urdu Quran translation | BLOCKED | Written authorization for Roman-script conversion and Instagram redistribution required; identify edition, translator, publisher and attribution |
| HadeethEnc | Urdu Hadith translation and Arabic grade metadata | BLOCKED for Roman-script publication | Written authorization for Roman-script conversion and Instagram redistribution required; match Arabic and Urdu IDs and grade, full reference and version |
| Tafsir/sharh | Evidence for explanation | NOT_APPROVED | Identify qualified source, edition, specific passage, and rights before use |
| Fonts, images, patterns | Visual assets | NOT_APPROVED | Record license and use scope, including public distribution and commercial use if relevant |

For QuranEnc and HadeethEnc, publicly available reuse terms prohibit modification, addition and deletion; they do not establish explicit Roman-script permission. API access does not confer that permission. Do not publish or transliterate restricted source text until appropriate written permission is recorded. Synthetic, clearly marked nonreligious fixtures may be used privately for development. Do not expose fixtures or drafts on a public site as religious content.

## Required record per source edition
source_id; provider; source_url; content_type; language; translator or applicable author; publisher; edition/version; retrieval timestamp UTC; raw SHA-256; terms_url; terms_review_date; permitted_operations; Roman-script permission; social-media reuse scope; commercial scope; attribution requirements; evidence_id and private evidence location; reviewer; approval date; expiry/review date; status. Missing, ambiguous, outdated or revoked approval means HOLD. No rights evidence in public repository. Record actual values, never placeholders as approvals.

## Permission workflow (Step 1.4)
1. Identify exact Urdu editions and underlying rights holders.
2. Request written confirmation of faithful Urdu-to-Latin transliteration, automated processing, public Instagram carousel and caption republication, and whether monetized use is allowed. Ask about version, attribution, copyright notice, transcript and corrections.
3. Save response privately; record scope and reviewer in registry. If refused or unanswered, choose a verified alternative with explicit permission or keep publication disabled.
4. Verify deterministic mapping with a qualified Urdu reviewer; ambiguity -> HOLD; do not ask AI to generate a new translation.
5. Review updated source terms/versions before each relevant run and suspend affected records on revocation or uncertainty. Verify vendor and font licenses as well.

## Permission request template (QuranEnc request sent; HadeethEnc not submitted)
Subject: Permission for faithful Roman Urdu rendering and Instagram educational use
Dear rights holder, I am developing DeenFlow AI, an educational Instagram carousel system for South Asian readers. May I faithfully transliterate your specific Urdu edition into Latin script without paraphrasing, reproduce the resulting text on Instagram slides and captions with the required attribution, and use automated processing with human verification? Please specify the authorized edition, required notices, version/update requirements, any limitations on excerpts or redistribution, and whether commercial or affiliate-supported use is permitted. I will not publish the transliterated text until the relevant written permission has been obtained. Thank you.

## Official references
- https://tanzil.net/docs/Text_License
- https://quranenc.com/en (Terms and Policies)
- https://quranenc.com/en/home/api/
- https://hadeethenc.com/en (Terms and Policies and contact form)
- https://documenter.getpostman.com/view/5211979/TVev3j7q (API reference; validate live schema during integration)

QuranEnc permission request sent on 2026-12-03; no approval received as of the latest mailbox check. HadeethEnc request prepared but not submitted. No permission granted or inferred, and no private API credentials tested. This is a policy deliverable, not clearance.
