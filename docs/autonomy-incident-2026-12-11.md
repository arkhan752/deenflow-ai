# Autonomy Incident Analysis — 11 December 2026: "run failed" spam, no post today

## Symptom (owner report)

- GitHub sends many "run failed" messages daily.
- Yesterday (2026-12-10) the post published autonomously; today (2026-12-11) no post.

## Evidence (live GitHub Actions runs, repo `arkhan752/deenflow-ai`)

Pipeline: Cloudflare scheduler → Phase 14 generation → Phase 15 critic/render →
Phase 18 semantic screen → Phase 22 release prep (Pages + READY reservation) →
Phase 21 publish (08:00 IST, scheduler dispatch / GitHub cron).

| Workflow | Observed behaviour |
|---|---|
| Phase 18 daily screen | **Failure on every run** (10+/day, e.g. `48818838692`, `48796612843`, `48734039617`), always `PHASE18 DAILY HOLD MISSING_OR_AMBIGUOUS_EVIDENCE`, exit 1 |
| Phase 22 release prep | `workflow_run` after Phase 18 always **skipped** (needs Phase 18 `success`); scheduled run `48742189763` green but `DAILY_RELEASE HOLD_NO_EXACT_APPROVAL` |
| Phase 15 critic/render | Green, but prints `PHASE15 CRITIC_HOLD EditorialError` / `CRITIC_ALREADY_ATTEMPTED` on every rerun; no new artifact |
| Phase 14 generation | Works; `SKIP_ALREADY_ATTEMPTED` (draft for 2026-12-12 exists) |
| Phase 21 publish | No morning run produced a post today; latest published date in D1/Meta reconcile = **2026-12-10** (`SUPERVISED-2026-12-10-AKHLAQ-10`, media `17973416268199350`) |
| Phase 30 QA / Phase 26 audit | Red today only because `TODAY_PUBLICATION_MISSING` (consequence, not cause) |
| Dec-10 publish | Worked: scheduler dispatch 02:23 UTC (`48456118718`), `PILOT RESULT PUBLISHED`, Meta matched |

Critic first-attempt failures (the trigger): run `48470896698` (draft for 12-11) and
run `48730213683` (draft for 12-12) both recorded `PHASE15_CRITIC HOLD` with
`CRITIC_HOLD EditorialError` on the **first** critic attempt for that draft.
Every later rerun hits the one-shot lock (`CRITIC_ALREADY_ATTEMPTED_OR_REJECTED`).

## Root causes

1. **Critic first attempt fails permanently for a draft.**
   The one-shot critic (Llama-4-Scout via Cloudflare Workers AI) raised
   `EditorialError` inside `review_critic` — either `strict_json` rejecting the
   model output or `validate_writer` in the payload. The exact field was hidden
   because `safe()` mapped `EditorialError` to its bare type name. By design the
   critic is never retried for the same draft (budget/no-blind-retry), so one
   bad model response kills that date's draft forever.

2. **Backup alternate never triggered for critic failure (deadlock).**
   `daily_backup.prepare()` only created the bounded backup draft after a
   semantic `SCREEN_HOLD` or a layout-overflow render HOLD. A critic HOLD/REJECT
   triggered nothing — yet Phase 18 requires a critic `PROSE_PASS` row, so the
   screen could never pass, Phase 22 automatic approval (needs `SCREEN_PASS`)
   could never fire, no READY reservation was created, and the Cloudflare
   scheduler correctly dispatched no publish. Hence: no post on 12-11, and
   12-12 would have missed too.

3. **Phase 18 turned expected HOLDs into red runs.**
   Missing/ambiguous evidence raised before any audit row was written and exited
   1, so GitHub mailed "run failed" on every cascade trigger (Phase 14/15
   schedules + scheduler dispatches + `workflow_run` chaining ≈ 8–10/day), and
   Phase 22's `workflow_run` job was skipped each time.

4. **Latent: Phase 22 `plan` also exited 1 on business HOLDs**
   (e.g. no verified relationship brief), which would have produced the same
   spam class once Phase 18 stopped failing.

5. **Contributing: GitHub `schedule:` crons are unreliable here.**
   Phase 21's morning crons did not fire this morning; the reliable trigger is
   the Cloudflare `deenflow-release-scheduler` Worker (which dispatched the
   successful 12-10 publish). GitHub crons remain only a fallback.

## Fixes applied (this commit)

- `scripts/phase18_daily_screen.py`
  - Labelled evidence failures: `MISSING_OR_AMBIGUOUS_BENCHMARK|CRITIC|RENDER`.
  - Missing critic/render/hash now writes a durable, idempotent `SCREEN_HOLD`
    audit row for the exact draft before raising (backup recovery + audit trail).
  - Business HOLDs (controlled `SmokeError`) exit **0** with `::warning::`;
    unexpected errors (DB/auth/network/bugs) still exit 1. No gate is weakened:
    HOLD still blocks release exactly as before.
- `scripts/daily_backup.py`
  - New `needs_alternate()`: semantic hold **or** layout overflow **or**
    critic HOLD/REJECT for the exact draft now permits the single bounded
    backup draft (distinct source pair, embedding below review threshold,
    renderable, separate `backup_critic` budget role).
- `scripts/phase15_review.py`
  - `safe()` surfaces sanitized `EditorialError` field messages and the critic
    lock reason, so the next failure is diagnosable from Actions logs alone.
  - Backup exhaustion (`NO_DISTINCT_BACKUP` etc.) is a logged business HOLD
    (exit 0), not a crash.
- `scripts/phase22_daily_release.py`
  - `plan` treats automatic-approval business HOLDs as `eligible=false`
    (exit 0, reason printed). Stage/reserve still fail hard on real errors.
- Tests: labelled-reason/audit-row + exit-code tests (Phase 18), critic-trigger
  and `safe()` tests (Phase 15/backup), plan-HOLD test (Phase 22). Local:
  20/20 affected tests pass; full suite 288 tests with only 3 pre-existing
  sandbox errors (missing Amiri fonts/RAQM locally; CI installs them).

## Recovery sequence after merge (no manual steps)

1. Next scheduler tick (15:22 / 19:22 / 21:22 IST) dispatches Phase 14 →
   `SKIP_ALREADY_ATTEMPTED` → Phase 15 runs for the 2026-12-12 draft.
2. Phase 15 `prepare()` sees critic HOLD → creates the bounded backup draft →
   fresh `backup_critic` review → 6-slide render → encrypted artifact.
3. Phase 18 screens the backup draft → `SCREEN_PASS` expected (0.76 threshold).
4. Phase 22 plan → automatic approval → Pages staging → atomic READY reservation.
5. 2026-12-12 07:53 IST scheduler dispatches Phase 21 (`publish:true`) →
   08:00 IST Instagram publication window.

**2026-12-11 is a missed day and cannot be recovered** (its draft date has
passed and no READY reservation exists; back-dating a post was never allowed).

## Remaining risks / owner verifications (not code defects)

- If the critic model repeatedly returns unparseable output, the backup critic
  may fail too; that date then HOLDs cleanly (no spam, no wrong post) and the
  sanitized reason will now show exactly why. A structured-output prompt change
  would be a separate, carefully tested follow-up.
- Meta access token: publishing worked on 12-10, so it is alive; owner should
  confirm its expiry date in the Meta app dashboard (long-lived tokens expire).
- Cloudflare scheduler Worker v10 dispatch (`HTTP 204`) — verified in practice
  by the 12-10 publish; recheck in Workers → Logs if a tick is ever missed.
- ChatGPT scheduled tasks retirement remains an owner UI action
  (see `docs/REMAINING_TASKS.md` Priority 3).
