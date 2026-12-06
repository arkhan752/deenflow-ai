# Phase 24 autonomous semantic calibration: measured result

2026-12-06 fixed-threshold holdout run 47615078471, BGE-M3, 24 new AI-authored original Roman Urdu pairs, six budget-admitted inference calls. Dataset SHA-256 2f07874a9e97a78c5efeffdd14b6613accb12bbc0414003690f0d71359d75173. D1 stage PHASE24_AUTONOMOUS_HOLDOUT, outcome TECHNICAL_HOLD.

- Frozen review threshold 0.658876; hard reject 0.82.
- 12 similar pairs: 4 incorrectly passed, 8 held.
- 8 distinct pairs: 6 passed, 2 held, no hard rejects.
- 4 exact pairs: all rejected.
- Lowest similar score 0.543676. Lowest two distinct scores 0.526767 and 0.562969. Any review threshold that catches all 12 similar pairs must be <=0.543676, allowing at most 1/8 distinct pairs to pass, below the 25% acceptance target. Threshold-only retuning on this test set is not a valid independent evaluation.

The global autonomous semantic calibration remains HOLD. Do not change the frozen production threshold or independent_dataset_review flag based on this result. The existing date-bound verified-source release path is unchanged. A future candidate approach should combine semantic embeddings with independently validated topic/concept or paraphrase classification, then evaluate on genuinely new independently labeled full-post pairs before activating unrestricted production. A separate reviewer must attest to dataset labels; AI-authored examples alone cannot establish independent human review. Calibration budget remains bounded, no paid fallback or repeat of admitted inference.

## Owner update — 2026-12-06

The owner states that independent human validation is completed and requests autonomous launch. This is recorded as an owner statement, not a verified dataset-specific reviewer attestation; exact reviewed dataset digest, reviewer report and reviewed labels were not supplied. It does not negate the measured four duplicate misses. Phase 25 adds a conservative hybrid diagnostic; a replay on previously seen examples is development evidence, not an untouched independent holdout. Existing date-bound automatic release remains enabled. No change to the unrestricted certification flag or existing READY reservation.
