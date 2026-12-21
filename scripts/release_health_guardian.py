"""Proactive Release Health Guardian agent for DeenFlow AI.

Performs read-only multi-surface verification across Cloudflare Worker health,
live GitHub Pages manifests/slides, Meta Graph token liveness, verified source
runway, D1 pipeline readiness, and GitHub Actions health. Auto-wakes the
Autonomous Recovery Agent on recoverable stalls and exits non-zero ONLY when
genuine human intervention is required.
"""
import datetime as dt
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ("scripts", "research", "editorial", "topics", "visual"):
    sys.path.insert(0, str(ROOT / folder))

from autonomous_recovery_agent import (
    IST,
    _next_step_map,
    dispatch_workflow,
    github_client,
    inspect_tomorrow_pipeline,
    recent_runs_snapshot,
    utc_budget_used,
)
from phase9_daily import preparation_date
from phase10_meta_reconcile import _graph_base
from phase14_generation import settings as generation_settings
from phase27_approved import available_pairs
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db, remote
from phase9_daily import canonical
from source_common import NoRedirect

MAX_JSON_BYTES = 512 * 1024
MAX_SLIDE_BYTES = 2 * 1024 * 1024
GUARDIAN_STAGE = "RELEASE_HEALTH_GUARDIAN"


def _load_json_config(rel_path):
    return json.loads((ROOT / rel_path).read_text(encoding="utf-8"))


def https_get_bytes(url, *, headers=None, timeout=15, max_bytes=MAX_JSON_BYTES):
    """Fetch bounded HTTPS response bytes without following redirects."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return 0, None, "HTTPS_REQUIRED"
    req_headers = {"User-Agent": "DeenFlow-HealthGuardian/1.0"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as resp:
            raw = resp.read(max_bytes + 1)
            if len(raw) > max_bytes:
                return resp.status, None, "RESPONSE_TOO_LARGE"
            return resp.status, raw, None
    except urllib.error.HTTPError as err:
        err_body = None
        try:
            err_body = err.read(32769)
        except Exception:
            pass
        finally:
            err.close()
        return err.code, err_body, f"HTTP_{err.code}"
    except (urllib.error.URLError, TimeoutError):
        return 0, None, "NETWORK_FAILURE"


def probe_worker_health(worker_url, *, fetcher=https_get_bytes, attempts=2, sleep_fn=time.sleep):
    """Check Cloudflare Worker /health endpoint with one quick transient retry."""
    if not worker_url:
        return {"checked": False, "ok": True, "reason": "NO_WORKER_URL"}
    health_url = worker_url.rstrip("/") + "/health"
    last_err = "UNKNOWN"
    for attempt in range(attempts):
        status, raw, err = fetcher(health_url, headers={"Accept": "application/json"}, timeout=15, max_bytes=65536)
        if err is None and status == 200 and raw:
            try:
                body = json.loads(raw.decode("utf-8"))
                return {"checked": True, "ok": True, "url": health_url, "service": body.get("service"), "mode": body.get("mode")}
            except Exception:
                last_err = "INVALID_WORKER_JSON"
        else:
            last_err = err or f"HTTP_{status}"
        if attempt + 1 < attempts:
            sleep_fn(1)
    return {"checked": True, "ok": False, "url": health_url, "error": last_err}


def verify_pages_release(pages_base, date_str, *, expected_post_id=None, fetcher=https_get_bytes):
    """Verify live GitHub Pages manifest and all 6 slide JPEG hashes for a READY date."""
    if not pages_base:
        return {"checked": False, "ok": True, "date": date_str, "reason": "NO_PAGES_BASE"}
    base = pages_base.rstrip("/") + "/"
    manifest_url = f"{base}manifest/{date_str}.json"
    status, raw, err = fetcher(manifest_url, headers={"Accept": "application/json"}, timeout=15, max_bytes=MAX_JSON_BYTES)
    if err is not None or status != 200 or not raw:
        return {"checked": True, "ok": False, "date": date_str, "error": f"MANIFEST_{err or status}"}
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except Exception:
        return {"checked": True, "ok": False, "date": date_str, "error": "MANIFEST_INVALID_JSON"}
    if manifest.get("status") != "READY" or manifest.get("post_date") != date_str:
        return {"checked": True, "ok": False, "date": date_str, "error": "MANIFEST_STATUS_OR_DATE"}
    if expected_post_id and manifest.get("post_id") != expected_post_id:
        return {"checked": True, "ok": False, "date": date_str, "error": "MANIFEST_POST_ID_MISMATCH"}
    slides = manifest.get("slides")
    if not isinstance(slides, list) or len(slides) != 6:
        return {"checked": True, "ok": False, "date": date_str, "error": "MANIFEST_SLIDE_COUNT"}
    for idx, slide in enumerate(slides, start=1):
        slide_url = slide.get("url")
        expected_sha = slide.get("sha256")
        if slide.get("position") != idx or not isinstance(slide_url, str) or not slide_url.startswith(base) or not expected_sha:
            return {"checked": True, "ok": False, "date": date_str, "error": f"SLIDE_{idx}_METADATA_INVALID"}
        s_status, s_raw, s_err = fetcher(slide_url, headers={"Accept": "image/jpeg"}, timeout=15, max_bytes=MAX_SLIDE_BYTES)
        if s_err is not None or s_status != 200 or not s_raw:
            return {"checked": True, "ok": False, "date": date_str, "error": f"SLIDE_{idx}_{s_err or s_status}"}
        if hashlib.sha256(s_raw).hexdigest() != expected_sha:
            return {"checked": True, "ok": False, "date": date_str, "error": f"SLIDE_{idx}_SHA_MISMATCH"}
    return {"checked": True, "ok": True, "date": date_str, "slides_verified": 6}


def probe_meta_token(publisher_cfg, meta_token, *, sample_media_id=None, fetcher=https_get_bytes):
    """Read-only verification of Meta access token liveness; never logs secret values."""
    token = (meta_token or "").strip()
    if not token:
        return {"checked": False, "ok": True, "reason": "NO_META_TOKEN"}
    base = _graph_base(publisher_cfg)
    targets = [base + "me?fields=id"]
    if sample_media_id:
        targets.append(base + f"{sample_media_id}?fields=id")
    last_result = {"checked": True, "ok": False, "fatal": False, "error": "META_UNKNOWN"}
    for idx, url in enumerate(targets):
        status, raw, err = fetcher(
            url,
            headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
            timeout=15,
            max_bytes=65536,
        )
        if err is None and status == 200 and raw:
            try:
                body = json.loads(raw.decode("utf-8"))
                if body.get("id"):
                    return {"checked": True, "ok": True, "account_id": str(body["id"])}
            except Exception:
                last_result = {"checked": True, "ok": False, "fatal": False, "error": "META_INVALID_JSON"}
                continue
        err_code = None
        if raw:
            try:
                err_code = json.loads(raw.decode("utf-8")).get("error", {}).get("code")
            except Exception:
                err_code = None
        if idx == 0 and err_code == 100 and len(targets) > 1:
            continue
        fatal = status == 401 or (status in (400, 403) and err_code in (None, 190, 102, 10, 200))
        last_result = {"checked": True, "ok": False, "fatal": fatal, "error": err or f"META_HTTP_{status}"}
        if fatal:
            return last_result
    return last_result


def count_verified_unused_pairs(query):
    """Count remaining approved, unused source pairs without raising on partial mock tables."""
    seeds = generation_settings()["candidate_seeds"]
    return len(available_pairs(query, seeds))


def evaluate_system_health(
    query,
    gh=None,
    *,
    now=None,
    dry_run=False,
    automation_cfg=None,
    publisher_cfg=None,
    meta_token="",
    fetcher=https_get_bytes,
    pair_counter=count_verified_unused_pairs,
    sleep_fn=time.sleep,
):
    """Audit all active release surfaces, escalate recovery if stalled, and return report."""
    now = now or dt.datetime.now(dt.timezone.utc)
    now_ist = now.astimezone(IST)
    today = now_ist.date().isoformat()
    tomorrow = (now_ist.date() + dt.timedelta(days=1)).isoformat()
    automation_cfg = automation_cfg if automation_cfg is not None else _load_json_config("config/automation_config.json")
    publisher_cfg = publisher_cfg if publisher_cfg is not None else _load_json_config("config/publisher_config.json")

    warnings = []
    blockers = []
    actions = []

    uncertain = query("SELECT post_id,publish_date,state FROM posts WHERE state IN ('PUBLISHING','PUBLISH_UNCERTAIN')")
    if uncertain:
        blockers.append({"code": "PUBLICATION_UNCERTAIN", "posts": uncertain})
        return {
            "stage": GUARDIAN_STAGE,
            "checked_at_utc": now.isoformat(),
            "today": today,
            "tomorrow": tomorrow,
            "blockers": blockers,
            "warnings": warnings,
            "actions": actions,
            "status": "HUMAN_ACTION_REQUIRED",
        }

    budget = utc_budget_used(query, now=now)
    snapshot = recent_runs_snapshot(gh, now=now)
    active = set(snapshot["active"])
    posts = query(
        "SELECT post_id,publish_date,state,published_at,manifest_sha256 FROM posts WHERE publish_date IN (?,?)",
        [today, tomorrow],
    )
    by_date = {r["publish_date"]: r for r in posts}
    today_row = by_date.get(today)
    tomorrow_row = by_date.get(tomorrow)
    today_state = today_row["state"] if today_row else "MISSING"
    tomorrow_diag = inspect_tomorrow_pipeline(query, tomorrow)

    worker_health = probe_worker_health(automation_cfg.get("worker_url", ""), fetcher=fetcher, sleep_fn=sleep_fn)
    if worker_health.get("checked") and not worker_health.get("ok"):
        blockers.append({"code": "WORKER_UNHEALTHY", "detail": worker_health})

    latest_pub = query(
        "SELECT instagram_media_id FROM posts WHERE state='PUBLISHED' AND instagram_media_id IS NOT NULL "
        "ORDER BY publish_date DESC LIMIT 1"
    )
    sample_media_id = latest_pub[0]["instagram_media_id"] if latest_pub else None
    meta_health = probe_meta_token(publisher_cfg, meta_token, sample_media_id=sample_media_id, fetcher=fetcher)
    if meta_health.get("checked") and not meta_health.get("ok"):
        if meta_health.get("fatal"):
            blockers.append({"code": "META_TOKEN_INVALID", "detail": meta_health})
        else:
            warnings.append({"code": "META_GRAPH_TRANSIENT", "detail": meta_health})

    pages_checks = []
    pages_base = automation_cfg.get("pages_base", "")
    if today_row and today_row["state"] == "READY" and now_ist.hour < 12:
        chk = verify_pages_release(pages_base, today, expected_post_id=today_row["post_id"], fetcher=fetcher)
        pages_checks.append(chk)
        if not chk.get("ok"):
            blockers.append({"code": "PAGES_ASSET_UNREADY", "date": today, "detail": chk})
    if tomorrow_row and tomorrow_row["state"] == "READY":
        chk = verify_pages_release(pages_base, tomorrow, expected_post_id=tomorrow_row["post_id"], fetcher=fetcher)
        pages_checks.append(chk)
        if not chk.get("ok"):
            if now_ist.hour >= 22:
                blockers.append({"code": "PAGES_ASSET_UNREADY", "date": tomorrow, "detail": chk})
            else:
                warnings.append({"code": "TOMORROW_PAGES_PROPAGATION_PENDING", "date": tomorrow, "detail": chk})

    verified_pairs = pair_counter(query)
    if verified_pairs == 0 and tomorrow_diag["next_action"] != "COMPLETE":
        blockers.append({"code": "NO_VERIFIED_PAIRS_LEFT", "verified_unused_pairs": 0})
    elif verified_pairs < 7:
        warnings.append({"code": "LOW_VERIFIED_PAIR_BUFFER", "verified_unused_pairs": verified_pairs})

    # Determine whether autonomous-recovery should be woken up cleanly.
    recovery_reasons = []
    in_morning_window = (8, 0) <= (now_ist.hour, now_ist.minute) <= (11, 50)
    if today_row and today_row["state"] == "READY" and not today_row.get("published_at") and in_morning_window:
        if "phase21-pilot.yml" not in active:
            recovery_reasons.append(f"Today ({today}) READY post pending morning publication")

    # Tomorrow's READY row is never evidence of today's release.
    if today_state not in ("PUBLISHED", "READY") and now_ist.hour < 12:
        warnings.append({"code": "TODAY_NOT_READY", "date": today, "state": today_state})
        if not blockers and not today_row and preparation_date(query, now, tomorrow) == today:
            step = inspect_tomorrow_pipeline(query, today)["next_action"]
            if step in _next_step_map():
                wf, needs_ai = _next_step_map()[step]
                if not needs_ai or not budget["exhausted"]:
                    actions.append(dispatch_workflow(
                        gh, active, query, wf, f"{today}:RESUME:{step}",
                        "Resume current-date preparation before publication", dry_run=dry_run,
                    ))

    if now_ist.hour >= 16 and str(tomorrow_diag.get("next_action", "")).startswith("DISPATCH_"):
        recovery_reasons.append(f"Tomorrow ({tomorrow}) stalled at {tomorrow_diag['next_action']}")

    today_missed = now_ist.hour >= 12 and today_state != "PUBLISHED"
    non_post_failures = [
        f for f in snapshot["failures"]
        if not (today_missed and f["workflow"] in ("phase26-operations-audit.yml", "phase30-autonomous-qa.yml"))
    ]
    if non_post_failures:
        recovery_reasons.append(f"Recent unrecovered failure: {non_post_failures[0]['workflow']}")

    if recovery_reasons and "autonomous-recovery.yml" not in active:
        actions.append(dispatch_workflow(
            gh,
            active,
            query,
            "autonomous-recovery.yml",
            f"GUARDIAN:{today}:{now_ist.hour:02d}",
            recovery_reasons[0],
            dry_run=dry_run,
            limit=3,
        ))

    if today_missed:
        incident = {"code": "TODAY_PUBLICATION_MISSED", "today": today, "today_state": today_state}
        # Keep the missed delivery visible separately from actionable failures.
        # Only a missing row with a verified upcoming asset set can be historical.
        if today_state == "MISSING" and any(c.get("date") == tomorrow and c.get("checked") and c.get("ok") and c.get("slides_verified")==6 for c in pages_checks):
            warnings.append(incident)
        else:
            blockers.append(incident)

    next_act = str(tomorrow_diag.get("next_action", ""))
    if next_act.startswith(("HOLD_", "BLOCKED_")):
        blockers.append({"code": next_act, "tomorrow": tomorrow, "detail": tomorrow_diag})
    elif now_ist.hour >= 22 and next_act != "COMPLETE":
        if budget.get("exhausted"):
            blockers.append({"code": "AI_BUDGET_EXHAUSTED", "tomorrow": tomorrow, "budget": budget})
        elif not any(a.get("action") == "DISPATCHED" for a in actions):
            blockers.append({"code": "TOMORROW_NOT_READY_AT_CUTOFF", "tomorrow": tomorrow, "next_action": next_act})

    if blockers:
        status = "HUMAN_ACTION_REQUIRED"
    elif any(a.get("action") == "DISPATCHED" for a in actions):
        status = "RECOVERY_DISPATCHED"
    elif warnings:
        status = "DEGRADED_WARN"
    else:
        status = "HEALTHY"

    return {
        "stage": GUARDIAN_STAGE,
        "checked_at_utc": now.isoformat(),
        "today": today,
        "today_state": today_state,
        "tomorrow": tomorrow,
        "tomorrow_pipeline": tomorrow_diag,
        "worker_health": worker_health,
        "meta_health": meta_health,
        "pages_checks": pages_checks,
        "verified_unused_pairs": verified_pairs,
        "budget": budget,
        "active_workflows": sorted(active),
        "recent_failures": snapshot["failures"],
        "actions": actions,
        "warnings": warnings,
        "blockers": blockers,
        "status": status,
    }


def write_outputs(report):
    temp = os.environ.get("RUNNER_TEMP", "").strip()
    if temp:
        (Path(temp) / "release-health-guardian-report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        lines = [
            "### DeenFlow Release Health Guardian",
            f"- **Status:** `{report['status']}`",
            f"- **Today ({report['today']}):** `{report.get('today_state', 'UNKNOWN')}`",
            f"- **Tomorrow ({report['tomorrow']}):** `{(report.get('tomorrow_pipeline') or {}).get('next_action', 'N/A')}`",
            f"- **Worker Health:** `{(report.get('worker_health') or {}).get('ok')}`",
            f"- **Verified Unused Pairs:** `{report.get('verified_unused_pairs', 'N/A')}`",
            f"- **Warnings / Blockers:** `{len(report.get('warnings', []))} / {len(report.get('blockers', []))}`",
        ]
        Path(summary_path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    token = secret("CLOUDFLARE_D1_API_TOKEN")
    db = find_db(token)
    query = lambda sql, params=None: remote(db, token, sql, params)
    dry_run = os.environ.get("GUARDIAN_DRY_RUN", "").lower() == "true"
    meta_token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    gh = github_client()
    report = evaluate_system_health(query, gh, dry_run=dry_run, meta_token=meta_token)
    write_outputs(report)
    if any(w["code"] == "TODAY_NOT_READY" for w in report["warnings"]):
        print("::warning::Current IST release is not ready. Check today's draft and reservation.")
    if any(w["code"] == "TODAY_PUBLICATION_MISSED" for w in report["warnings"]):
        print("::warning::Today's release was missed. Next release assets verified. No late upload.")
    print("RELEASE_HEALTH_GUARDIAN " + canonical(report), flush=True)
    if report["blockers"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
