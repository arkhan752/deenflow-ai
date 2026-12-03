# Phase 5 — Roman Urdu Transliteration Engine

Status: technical foundation implemented and 23 synthetic offline tests passed. Actual source transliteration, human-reviewed mapping, independent live language review and production acceptance remain blocked.

## Document reconciliation
The original Phase 5 build plan describes GPT-OSS-20B Romanization followed by an independent model review and manual review of the first 10–20 posts. The later Master Rulebook explicitly prohibits AI-generated transliteration and requires deterministic human-reviewed mapping. This implementation follows the stricter later policy. The GPT-OSS writer is not used to generate transliteration. Llama 4 Scout is an advisory independent reviewer only; it cannot rewrite output. Fourteen supervised posts remain required by the current master configuration, within the original 10–20 range. The code enforces private review for all candidates, not just the initial sample.

## Pipeline
1. Accept only a provider and reference identifier, not arbitrary purported source text. Check edition-specific rights, evidence, reviewer and current review dates before fetching. QuranEnc integration uses the Phase 4 approved connector; HadeethEnc remains blocked until exact edition evidence is available.
2. Load a privately stored, human-reviewed mapping file from DEENFLOW_ROMAN_PROFILE_PATH. Verify the profile ID, version, reviewer, evidence, dates and SHA-256 pin against both master_rules.json and roman_urdu_config.json. No actual approved profile is present.
3. Preserve exact Urdu code points and lexical sequence, map one reviewed Urdu token to one Latin word, retain whitespace, map specified punctuation/digits deterministically. Unknown, ambiguous, unsupported or unreviewed entries stop with REVIEW_REQUIRED. No character-level guessed spelling, translation, paraphrase or AI text generation.
4. Recompute expected output and word alignment; reject any additions, omissions, rearrangement, changed spelling or unsupported characters. Audit includes exact Urdu and Roman hashes, source payload hash, edition, translator, publisher, attribution, source and rights evidence IDs, profile/version/hash and engine version.
5. Optional independent Llama 4 Scout review uses strict nine-boolean JSON schema with no rewritten text permitted. It requires explicit source permission for external AI processing, enabled configuration and confirmed free quota. No AI calls in Phase 5 testing. The model alias is recorded; immutable provider revision is not known. AI verdict is not a religious or linguistic certification.
6. Human review requires a private authorized reviewer, receipt matching exact candidate digest, UTC date, evidence ID, passed independent review and eight review checks. Receipt schema validation is not authentication; trusted private reviewer identity and evidence storage integration is still required. All candidates and receipt-validation outputs explicitly set publishable=false.

## Files
- roman/roman_urdu_engine.py — separate deterministic module
- roman/roman_urdu_reviewer.py — review-only Cloudflare adapter, versioned prompt, strict result schema
- roman/human_review.py — digest-bound private receipt schema validation
- config/roman_urdu_config.json — fail-closed configuration
- config/roman_mapping.template.json — empty private profile template, not an approved dictionary
- config/roman_review_receipt.template.json — empty human review receipt template
- tests/test_phase5_roman.py — synthetic nonlinguistic code-point tests, no religious text or actual mapping
- .github/workflows/phase5-roman-urdu.yml — offline read-only test workflow, no secrets or source network calls

## Verification
GitHub Actions run https://github.com/arkhan752/deenflow-ai/actions/runs/47181230015 completed successfully: 23 tests and PHASE5_FAIL_CLOSED_PASS. Mocked profile and API tests verify software behavior, not real Urdu linguistic fidelity. The engine does not generate actual religious content in the present configuration. No new dependency, new paid service, AI invocation, D1 production record, or Instagram post.

## Remaining acceptance
Obtain and verify written Roman-script and social-media rights for the exact Urdu editions (plus cloud processing permission for external AI review); HadeethEnc edition evidence remains missing. Identify a qualified Urdu/Roman Urdu reviewer, privately construct and approve a context-sensitive word mapping profile; ambiguous words remain HOLD. Store mapping/evidence outside public GitHub and set approval metadata only after documented review. Independently review real approved samples and integrate authenticated review receipts before production acceptance. Complete first 14 supervised posts with manual linguistic review and all launch gates. No approval or launch inferred from test success. Phase 6 design can continue using synthetic fixtures, while Phase 5 real-content acceptance remains blocked.
