"""Autonomous pipeline monitor, failure detector, and bounded self-healing agent.

Inspects D1 release state and recent GitHub Actions runs on main to detect
stalled daily preparation, transient workflow failures, or missed morning
publication triggers, and dispatches bounded idempotent recovery actions without
weakening source, semantic, budget, or publication safety gates.
"""
import datetime as dt, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
for folder in ("scripts", "research", "editorial", "topics", "visual"):
    sys.path.insert(0, str(ROOT / folder))

from phase3_cloudflare import SmokeError, secret
from phase6_seed_d1 import find_db, remote
from phase9_daily import canonical, sha, preparation_date
from phase9_live_budget import APP_CAP

STAGE = "AUTONOMOUS_RECOVERY_AGENT"
IST = ZoneInfo("Asia/Kolkata")
MAX_DAILY_RECOVERIES_PER_KEY = 2
ACTIVE_STATUSES = frozenset({"queued", "in_progress", "waiting", "pending", "requested"})
PIPELINE_WORKFLOWS = frozenset({
    "phase14-generation.yml",
    "phase15-review.yml",
    "phase18-daily-screen.yml",
    "phase22-daily-release.yml",
})
SAFE_RERUN_WORKFLOWS = PIPELINE_WORKFLOWS | frozenset({
    "phase9-10-health.yml",
    "phase23-source-library.yml",
    "phase26-operations-audit.yml",
    "phase28-integration-replay.yml",
    "phase28-readiness.yml",
    "phase29-source-approval.yml",
    "phase30-autonomous-qa.yml",
})


def github_client(token=None, repo=None):
    """Build a bounded GitHub REST API request helper using repository token."""
    tok = token if token is not None else os.environ.get("GITHUB_TOKEN", "").strip()
    rep = repo if repo is not None else os.environ.get("GITHUB_REPOSITORY", "arkhan752/deenflow-ai").strip()
    if not tok or not rep:
        return None

    def request(method, path, body=None):
        url = f"https://api.github.com/repos/{rep}{path}"
        headers = {
            "Authorization": f"Bearer {tok}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "DeenFlow-RecoveryAgent/1.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as err:
            raw = err.read(512).decode("utf-8", "replace")
            raise SmokeError(f"GITHUB_API_{err.code}") from None
        except (urllib.error.URLError, TimeoutError):
            raise SmokeError("GITHUB_API_NETWORK") from None

    def bounded(method, path, body=None):
        # Never replay a dispatch or rerun after a lost acknowledgement.
        for attempt in range(3):
            try:
                return request(method, path, body)
            except SmokeError as error:
                if method != "GET" or attempt == 2 or str(error) not in {
                    "GITHUB_API_NETWORK", "GITHUB_API_408", "GITHUB_API_500",
                    "GITHUB_API_502", "GITHUB_API_503", "GITHUB_API_504",
                }:
                    raise
                time.sleep(2 ** attempt)
    return bounded


def workflow_basename(run_obj):
    path = str(run_obj.get("path") or "")
    return path.rsplit("/", 1)[-1] if path else ""


def recent_runs_snapshot(gh, now=None, lookback_hours=18):
    """Summarize active workflows, latest runs, and stale unrecovered failures."""
    if gh is None:
        return {"active": set(), "latest": {}, "failures": [], "recent_runs": []}
    now = now or dt.datetime.now(dt.timezone.utc)
    cutoff = now - dt.timedelta(hours=lookback_hours)
    status, payload = gh("GET", "/actions/runs?branch=main&per_page=40")
    if status != 200 or not isinstance(payload, dict):
        raise SmokeError("GITHUB_RUNS_UNAVAILABLE")
    runs = payload.get("workflow_runs") or []
    active = set()
    latest = {}
    for r in runs:
        wf = workflow_basename(r)
        if not wf:
            continue
        if r.get("status") in ACTIVE_STATUSES:
            active.add(wf)
        latest.setdefault(wf, r)
    failures = []
    for wf, r in latest.items():
        if wf not in SAFE_RERUN_WORKFLOWS:
            continue
        if r.get("conclusion") not in ("failure", "timed_out"):
            continue
        created = dt.datetime.fromisoformat(str(r["created_at"]).replace("Z", "+00:00"))
        if created >= cutoff:
            failures.append({
                "id": r["id"],
                "workflow": wf,
                "name": r.get("name") or wf,
                "conclusion": r.get("conclusion"),
                "created_at": r["created_at"],
            })
    return {"active": active, "latest": latest, "failures": failures, "recent_runs": runs}


def utc_budget_used(query, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    utc_day = now.date().isoformat()
    rows = query(
        "SELECT COALESCE(SUM(CAST(COALESCE(json_extract(detail,'$.upper_neurons'),json_extract(detail,'$.estimated_neurons')) AS INTEGER)), 0) AS used "
        "FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.utc_day')=?",
        [utc_day],
    )
    used = int(rows[0]["used"] or 0) if rows else 0
    return {"utc_day": utc_day, "used_neurons": used, "app_cap": APP_CAP, "exhausted": used >= APP_CAP}


def claim_recovery_slot(query, lock_key, detail, limit=MAX_DAILY_RECOVERIES_PER_KEY):
    """Atomically reserve one bounded recovery slot in execution_logs."""
    prior = query(
        "SELECT COUNT(*) AS n FROM execution_logs WHERE stage=? AND json_extract(detail,'$.lock_key')=?",
        [STAGE, lock_key],
    )
    count = int(prior[0]["n"] or 0) if prior else 0
    if count >= limit:
        return None
    attempt = count + 1
    run_id = f"RECOVERY-{lock_key}-{attempt}"
    payload = canonical({**detail, "lock_key": lock_key, "attempt": attempt, "publishable": False})
    inserted = query(
        "INSERT INTO execution_logs(run_id,stage,outcome,detail) "
        "SELECT ?,?,'CLAIMED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",
        [run_id, STAGE, payload, run_id, STAGE],
    )
    return run_id if inserted == [{"run_id": run_id}] else None


def inspect_tomorrow_pipeline(query, tomorrow):
    """Inspect exact preparation state for tomorrow IST without mutating D1."""
    from daily_backup import candidate_rows, review_key

    post_rows = query("SELECT post_id,state FROM posts WHERE publish_date=? LIMIT 1", [tomorrow])
    if post_rows:
        st = post_rows[0]["state"]
        return {
            "date": tomorrow,
            "post_state": st,
            "next_action": "COMPLETE" if st in ("READY", "PUBLISHED") else f"BLOCKED_POST_{st}",
        }

    try:
        rows = candidate_rows(query, tomorrow)
    except SmokeError as err:
        return {"date": tomorrow, "post_state": "MISSING", "next_action": f"HOLD_{err}"}

    p14_holds = query(
        "SELECT run_id,outcome,json_extract(detail,'$.failed_stage') AS failed_stage,json_extract(detail,'$.reason') AS reason "
        "FROM execution_logs WHERE stage='PHASE14_PRIVATE_GENERATION' AND run_id LIKE ? ORDER BY log_id",
        [f"PHASE14-{tomorrow}%"],
    )
    if not rows:
        fallback_ran = any(r["run_id"] == f"PHASE14-{tomorrow}-fallback" and r["outcome"] == "HOLD" for r in p14_holds)
        return {
            "date": tomorrow,
            "post_state": "MISSING",
            "draft_count": 0,
            "phase14_holds": p14_holds,
            "next_action": "HOLD_PHASE14_EXHAUSTED" if fallback_ran else "DISPATCH_PHASE14",
        }

    draft = json.loads(rows[0]["detail"])
    digest = sha(canonical(draft).encode())
    rkey = review_key(tomorrow, draft)
    is_backup = bool(draft.get("replaces_sha256"))

    critic = query(
        "SELECT outcome,json_extract(detail,'$.draft_sha256') AS draft_sha256,json_extract(detail,'$.reason') AS reason "
        "FROM execution_logs WHERE run_id=? AND stage='PHASE15_CRITIC' ORDER BY log_id DESC LIMIT 1",
        [rkey],
    )
    render = query(
        "SELECT outcome,json_extract(detail,'$.draft_sha256') AS draft_sha256,json_extract(detail,'$.reason') AS reason "
        "FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' ORDER BY log_id DESC LIMIT 1",
        [rkey],
    )
    critic_out = critic[0]["outcome"] if critic and critic[0]["draft_sha256"] == digest else None
    render_out = render[0]["outcome"] if render and render[0]["draft_sha256"] == digest else None

    if critic_out == "PROSE_PASS" and render_out == "ENCRYPTED_REVIEW_READY":
        screen = query(
            "SELECT outcome,json_extract(detail,'$.reason') AS reason FROM execution_logs "
            "WHERE stage='PHASE18_DAILY_SEMANTIC' AND json_extract(detail,'$.draft_sha256')=? AND json_extract(detail,'$.date')=? "
            "ORDER BY log_id DESC LIMIT 1",
            [digest, tomorrow],
        )
        screen_out = screen[0]["outcome"] if screen else None
        if screen_out == "SCREEN_PASS":
            action = "DISPATCH_PHASE22"
        elif screen_out in ("SCREEN_HOLD", "SCREEN_REJECT"):
            action = "HOLD_SEMANTIC_EXHAUSTED" if is_backup else "DISPATCH_PHASE15_BACKUP"
        else:
            action = "DISPATCH_PHASE18"
        return {
            "date": tomorrow,
            "post_state": "MISSING",
            "topic_id": draft.get("topic_id"),
            "is_backup": is_backup,
            "critic_outcome": critic_out,
            "render_outcome": render_out,
            "screen_outcome": screen_out,
            "next_action": action,
        }

    if is_backup and critic_out in ("HOLD", "REJECT"):
        action = "HOLD_CRITIC_BACKUP_EXHAUSTED"
    elif is_backup and render_out == "HOLD":
        local_tried = query(
            "SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE15_LOCAL_LAYOUT_V3' LIMIT 1",
            [rkey],
        )
        action = "HOLD_RENDER_BACKUP_EXHAUSTED" if local_tried else "DISPATCH_PHASE15"
    else:
        action = "DISPATCH_PHASE15"
    return {
        "date": tomorrow,
        "post_state": "MISSING",
        "topic_id": draft.get("topic_id"),
        "is_backup": is_backup,
        "critic_outcome": critic_out,
        "render_outcome": render_out,
        "next_action": action,
    }


def submit_once(gh, query, slot, workflow, path, body):
    # A claimed slot is not an acknowledged request. Retain the lock if
    # GitHub loses the response, and never count acceptance as publication.
    outcome = "ACK_UNKNOWN"
    try:
        status, _ = gh("POST", path, body)
        outcome = "DISPATCHED" if status in (200, 201, 204) else "NOT_ACCEPTED"
        return status
    finally:
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?)",
              [slot, "RECOVERY_DISPATCH_RECEIPT", outcome,
               canonical({"workflow": workflow, "publishable": False})])


def dispatch_workflow(gh, active, query, workflow_file, lock_key, reason, *, inputs=None, dry_run=False, limit=MAX_DAILY_RECOVERIES_PER_KEY):
    if gh is None:
        return {"action": "SKIP_NO_GITHUB_TOKEN", "workflow": workflow_file, "reason": reason}
    if workflow_file in active:
        return {"action": "SKIP_ALREADY_RUNNING", "workflow": workflow_file, "reason": reason}
    if dry_run:
        return {"action": "DRY_RUN_WOULD_DISPATCH", "workflow": workflow_file, "lock_key": lock_key, "reason": reason}
    slot = claim_recovery_slot(query, lock_key, {"workflow": workflow_file, "reason": reason}, limit=limit)
    if not slot:
        return {"action": "SKIP_RECOVERY_CAP_REACHED", "workflow": workflow_file, "lock_key": lock_key, "reason": reason}
    body = {"ref": "main"}
    if inputs:
        body["inputs"] = inputs
    status = submit_once(gh, query, slot, workflow_file, f"/actions/workflows/{workflow_file}/dispatches", body)
    if status not in (200, 201, 204):
        raise SmokeError(f"DISPATCH_FAILED_{status}")
    active.add(workflow_file)
    return {"action": "DISPATCHED", "workflow": workflow_file, "recovery_id": slot, "reason": reason}


def wait_for_workflow_completion(gh, workflow_file, prev_run_id, *, timeout_seconds=240, poll_seconds=15, sleep_fn=time.sleep):
    """Wait boundedly until a newly dispatched workflow run appears and completes."""
    if gh is None:
        return None
    deadline = time.monotonic() + timeout_seconds
    seen_new = False
    while True:
        sleep_fn(poll_seconds)
        snap = recent_runs_snapshot(gh)
        latest = snap["latest"].get(workflow_file)
        if latest and latest.get("id") != prev_run_id:
            seen_new = True
            if workflow_file not in snap["active"] and latest.get("status") == "completed":
                return snap
        if time.monotonic() >= deadline or (seen_new is False and time.monotonic() >= deadline - max(0, timeout_seconds - 45) and workflow_file not in snap["active"] and latest and latest.get("status") == "completed"):
            return snap


def _next_step_map():
    return {
        "DISPATCH_PHASE14": ("phase14-generation.yml", True),
        "DISPATCH_PHASE15": ("phase15-review.yml", True),
        "DISPATCH_PHASE15_BACKUP": ("phase15-review.yml", True),
        "DISPATCH_PHASE18": ("phase18-daily-screen.yml", True),
        "DISPATCH_PHASE22": ("phase22-daily-release.yml", False),
    }


def diagnose_and_recover(query, gh=None, *, now=None, trigger_event="schedule", dry_run=False, follow=False, sleep_fn=time.sleep, max_follow_steps=4, follow_timeout_seconds=240, poll_seconds=15):
    """Run end-to-end health detection and bounded self-healing recovery."""
    now = now or dt.datetime.now(dt.timezone.utc)
    now_ist = now.astimezone(IST)
    today = now_ist.date().isoformat()
    tomorrow = (now_ist.date() + dt.timedelta(days=1)).isoformat()

    uncertain = query("SELECT post_id,publish_date,state FROM posts WHERE state IN ('PUBLISHING','PUBLISH_UNCERTAIN')")
    budget = utc_budget_used(query, now=now)
    snapshot = recent_runs_snapshot(gh, now=now)
    active = set(snapshot["active"])
    prev_run_ids = {wf: (snapshot["latest"].get(wf) or {}).get("id") for wf in PIPELINE_WORKFLOWS}
    actions = []
    blockers = []

    if uncertain:
        blockers.append({"code": "PUBLICATION_UNCERTAIN", "posts": uncertain})
        return {
            "stage": STAGE,
            "checked_at_utc": now.isoformat(),
            "today": today,
            "today_post_state": next((r["state"] for r in uncertain if r["publish_date"]==today), "NOT_CHECKED"),
            "tomorrow_pipeline": {"next_action": "BLOCKED_PUBLICATION_UNCERTAIN"},
            "tomorrow": tomorrow,
            "budget": budget,
            "blockers": blockers,
            "actions": actions,
            "status": "HUMAN_ACTION_REQUIRED",
        }

    # 1. Morning publication catch-up ONLY inside official delivery window.
    today_posts = query("SELECT post_id,state,published_at FROM posts WHERE publish_date=? LIMIT 1", [today])
    in_morning_window = (8, 0) <= (now_ist.hour, now_ist.minute) <= (11, 50)
    if today_posts and today_posts[0]["state"] == "READY" and not today_posts[0]["published_at"] and in_morning_window:
        actions.append(dispatch_workflow(
            gh, active, query, "phase21-pilot.yml", f"{today}:DISPATCH_PHASE21",
            "READY post pending morning publication window",
            inputs={"publish": True, "release_date": today}, dry_run=dry_run,
        ))
    elif (not today_posts and trigger_event in ("schedule","workflow_dispatch","workflow_run")
          and preparation_date(query, now, tomorrow, release_only=True) == today):
        # Resume from durable state even if the original writer never started.
        step = inspect_tomorrow_pipeline(query, today)["next_action"]
        late = (now_ist.hour, now_ist.minute) >= (10, 30)
        if late and step != "DISPATCH_PHASE22":
            blockers.append({"code": "LATE_RELEASE_NOT_SCREENED", "today": today})
        elif step in _next_step_map():
            wf, needs_ai = _next_step_map()[step]
            if needs_ai and budget["exhausted"]:
                blockers.append({"code": "AI_BUDGET_EXHAUSTED", "today": today})
            else:
                actions.append(dispatch_workflow(
                    gh, active, query, wf, f"{today}:RESUME:{step}" + (":FINAL" if late else ""),
                    "Resume unfinished current-date review before release cutoff", dry_run=dry_run,
                    limit=1 if late else MAX_DAILY_RECOVERIES_PER_KEY,
                ))
        else:
            blockers.append({"code": step, "today": today})
    elif now_ist.hour >= 12 and (not today_posts or today_posts[0]["state"] != "PUBLISHED"):
        blockers.append({"code": "TODAY_PUBLICATION_MISSED", "today": today, "post": today_posts[0] if today_posts else None})

    # 2. Next-day preparation pipeline verification & self-healing (with optional wait-and-chain continuation).
    step_map = _next_step_map()
    should_check_tomorrow = (
        now_ist.hour >= 15
        or (trigger_event == "workflow_dispatch" and now_ist.hour >= 12)
        or (trigger_event == "workflow_run" and now_ist.hour >= 12)
    )
    tomorrow_diag = inspect_tomorrow_pipeline(query, tomorrow)
    steps_done = 0
    while should_check_tomorrow:
        next_act = tomorrow_diag["next_action"]
        if next_act not in step_map:
            if next_act.startswith("HOLD_") or next_act.startswith("BLOCKED_"):
                blockers.append({"code": next_act, "tomorrow": tomorrow, "detail": tomorrow_diag})
            break
        wf, needs_ai = step_map[next_act]
        budget = utc_budget_used(query, now=now)
        if needs_ai and budget["exhausted"]:
            blockers.append({"code": "AI_BUDGET_EXHAUSTED", "tomorrow": tomorrow, "pending_step": next_act})
            break
        act = dispatch_workflow(
            gh, active, query, wf, f"{tomorrow}:{next_act}", f"Stalled tomorrow pipeline step {next_act}", dry_run=dry_run
        )
        actions.append(act)
        if not follow or dry_run or gh is None or act.get("action") != "DISPATCHED" or steps_done >= max_follow_steps:
            break
        steps_done += 1
        snap = wait_for_workflow_completion(
            gh, wf, prev_run_ids.get(wf), timeout_seconds=follow_timeout_seconds, poll_seconds=poll_seconds, sleep_fn=sleep_fn
        )
        if snap:
            active = set(snap["active"])
            prev_run_ids = {w: (snap["latest"].get(w) or {}).get("id") for w in PIPELINE_WORKFLOWS}
            snapshot = snap
        tomorrow_diag = inspect_tomorrow_pipeline(query, tomorrow)
        if tomorrow_diag["next_action"] == next_act:
            # Do not burn the second recovery slot on unchanged evidence.
            # Leave it for the next independently scheduled health check.
            if wf not in active:
                blockers.append({"code":"NO_VERIFIED_PROGRESS", "workflow":wf, "date":tomorrow})
            break

    # 3. Transient failed non-publish workflow runs (max 1 rerun per exact run ID).
    dispatched_workflows = {a.get("workflow") for a in actions if a.get("action") == "DISPATCHED"}
    for fail in snapshot["failures"]:
        wf = fail["workflow"]
        # Historic pipeline runs may contain obsolete code or target a different day.
        # For these use the live state machine above and always dispatch main.
        if wf in PIPELINE_WORKFLOWS or wf in dispatched_workflows or wf in active:
            continue
        if wf == "phase26-operations-audit.yml" or wf == "phase30-autonomous-qa.yml":
            # Avoid rerunning post-cutoff alerts when the failure is simply a missed today publication.
            if any(b["code"] == "TODAY_PUBLICATION_MISSED" for b in blockers):
                continue
        if gh is None:
            continue
        if dry_run:
            actions.append({"action": "DRY_RUN_WOULD_RERUN", "workflow": wf, "run_id": fail["id"]})
            continue
        slot = claim_recovery_slot(query, f"RERUN-{fail['id']}", {"workflow": wf, "failed_run_id": fail["id"]}, limit=1)
        if not slot:
            continue
        status = submit_once(gh, query, slot, wf, f"/actions/runs/{fail['id']}/rerun-failed-jobs", {})
        actions.append({"action": "RERUN_FAILED_JOBS" if status in (200, 201, 204) else f"RERUN_HTTP_{status}", "workflow": wf, "failed_run_id": fail["id"], "recovery_id": slot})

    if not today_posts and now_ist.hour < 12 and not actions and not blockers:
        blockers.append({"code":"CURRENT_RELEASE_MISSING", "date":today})
    for action in actions:
        if action["action"] in ("SKIP_RECOVERY_CAP_REACHED","SKIP_NO_GITHUB_TOKEN"):
            blockers.append({"code":action["action"],"workflow":action["workflow"]})
    report = {
        "stage": STAGE,
        "checked_at_utc": now.isoformat(),
        "today": today,
        "today_post_state": today_posts[0]["state"] if today_posts else "MISSING",
        "tomorrow": tomorrow,
        "tomorrow_pipeline": tomorrow_diag,
        "budget": budget,
        "active_workflows": sorted(active),
        "recent_failures": snapshot["failures"],
        "actions": actions,
        "blockers": blockers,
        "status": "HUMAN_ACTION_REQUIRED" if blockers else ("ACTION_PENDING_VERIFICATION" if actions else "HEALTHY"),
    }
    return report


def write_summary(report):
    temp = os.environ.get("RUNNER_TEMP", "").strip()
    if temp:
        out = Path(temp) / "autonomous-recovery-report.json"
        out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        lines = [
            "### DeenFlow Autonomous Recovery Agent",
            f"- **Status:** `{report['status']}`",
            f"- **Today ({report['today']}):** `{report['today_post_state']}`",
            f"- **Tomorrow ({report['tomorrow']}):** `{report['tomorrow_pipeline'].get('next_action')}`",
            f"- **AI Budget (UTC {report['budget']['utc_day']}):** `{report['budget']['used_neurons']} / {report['budget']['app_cap']}`",
            f"- **Actions Taken:** `{len(report['actions'])}`",
            f"- **Blockers:** `{len(report['blockers'])}`",
        ]
        Path(summary_path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    token = secret("CLOUDFLARE_D1_API_TOKEN")
    db = find_db(token)
    query = lambda sql, params=None: remote(db, token, sql, params)
    dry_run = os.environ.get("RECOVERY_DRY_RUN", "").lower() == "true"
    follow = os.environ.get("RECOVERY_FOLLOW", "true").lower() == "true" and not dry_run
    trigger = os.environ.get("GITHUB_EVENT_NAME", "schedule")
    gh = github_client()
    report = diagnose_and_recover(query, gh, trigger_event=trigger, dry_run=dry_run, follow=follow)
    write_summary(report)
    for item in report["blockers"]:
        print("::warning::Release recovery requires attention: "+item["code"])
    print("AUTONOMOUS_RECOVERY_REPORT " + canonical(report), flush=True)


if __name__ == "__main__":
    main()
