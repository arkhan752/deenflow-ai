# Phase 28 final sign-off for corrected benchmark v2

The user supplied a Gemini semantic review dated 2026-12-06, attesting blind review of all 100 original pairs. It approved 95 and specified five exact label corrections. V2 applies ONLY those label changes (all text, IDs and train/holdout assignments remain unchanged), and records the conditional review separately. The original dataset and review are archived under data/topics/archive/.

Corrected records: P28-similar-21 similar -> related; P28-related-07, P28-related-10, P28-related-12 and P28-related-20 related -> distinct. IDs are immutable, so the ID prefix may differ from the corrected label. The corrected distribution is 34 similar, 15 exact, 17 related, 34 distinct. No text rewrites, class balancing, threshold changes or model-score based decisions were made.

Final sign-off remains pending. Reviewer should verify the five corrected labels and confirm the 95 previously approved records still apply to v2. Review without model similarity scores. Supply explicit approval for all 100 IDs, corrected dataset SHA-256 and corrected label SHA-256 from the readiness audit, date and reviewer identifier. The owner-supplied AI review is not independently authenticated. Do not claim human review or invent approval. Real holdout inference remains locked until digest-bound final review is admitted. Training may use available quota; no paid fallback.

See data/topics/phase28_benchmark.json and data/topics/archive/phase28_review_v1_conditional.json.
