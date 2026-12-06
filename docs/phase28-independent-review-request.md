# Phase 28 exact benchmark label review
Review the 100 records in data/topics/phase28_benchmark.json **before seeing model scores**. This is a review of Roman Urdu semantic equivalence, not an Islamic source-authentication exercise. Independently assess all IDs. Exact = identical normalized text; similar = substantially identical central actionable message even with paraphrase; related = common theme but meaningfully different central instruction; distinct = genuinely different central lesson. Flag ambiguous cases, negations, scope differences, and wording that should be corrected. If any labels change, do not approve the existing digest; supply corrections by ID and freeze a new version before inference.

Current dataset SHA-256: 51a1bc059205e11e3a5f2ec5e008ed1892f559bec370eeb8afc8dd2f9d8d10cd
Current label SHA-256: b3321a1a346f51562007a0592b9f4216780c392f34b5a356d493f549a66c7b06

For unchanged labels supply a dated reviewer report with the above hashes, all reviewed IDs, verdict and a non-identifying reviewer code. Do not fabricate independence. An owner-supplied review is recorded as attested; reviewer identity is not independently verified. No real model holdout scores are generated until review is admitted. Training scores are not a held-out result.

Daily quota: existing eight semantic calibration calls, up to four per Phase 28 run. 25 batches total for 100 pairs; exact dates depend on remaining account quota and any competing calibration tasks. No quota bypass, paid fallback or blind retry.

The quota-free readiness workflow reports dataset QA and replays actual stored screens. It does not certify new model accuracy. Final shadow certification, new immutable-snapshot live validation, and controlled production promotion are separate gates. Existing production threshold and schedule remain unchanged.
