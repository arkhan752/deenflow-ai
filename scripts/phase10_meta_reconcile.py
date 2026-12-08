"""Read-only reconciliation of D1 PUBLISHED Instagram media IDs against Meta Graph API.
Never creates containers or posts; never prints access tokens or source prose.
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ("scripts",):
    sys.path.insert(0, str(ROOT / folder))

from phase3_cloudflare import secret
from phase6_seed_d1 import find_db, remote
from phase9_daily import SmokeError, canonical


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _graph_base(config):
    version = config["graph_version"]
    mode = config.get("login_mode", "INSTAGRAM_LOGIN")
    hosts = {"UNIFIED_LOGIN": "https://graph.facebook.com", "INSTAGRAM_LOGIN": "https://graph.instagram.com"}
    if mode not in hosts or config.get("graph_host") != hosts[mode]:
        raise ValueError("META_HOST_MODE_MISMATCH")
    if not re.fullmatch(r"v[0-9]{2}\.0", version):
        raise ValueError("META_VERSION")
    return hosts[mode] + "/" + version + "/"


def fetch_media(base, token, media_id):
    if not re.fullmatch(r"[0-9]{1,32}", str(media_id or "")):
        raise ValueError("META_MEDIA_ID_FORMAT")
    url = base + str(media_id) + "?fields=id,media_type,media_product_type,timestamp,caption,children{id}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "User-Agent": "DeenFlow-ReadOnly-Reconcile/1.0",
        },
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=20) as r:
            raw = r.read(65537)
            if r.status != 200 or len(raw) > 65536:
                raise ValueError("META_RECONCILE_RESPONSE")
            data = json.loads(raw)
            if "error" in data or str(data.get("id", "")) != str(media_id):
                raise ValueError("META_RECONCILE_MISMATCH")
            return data
    except urllib.error.HTTPError as e:
        code = subcode = "UNKNOWN"
        try:
            err = json.loads(e.read(32769)).get("error", {})
            num = lambda v: str(v) if type(v) is int and 0 <= v <= 9999999 else "UNKNOWN"
            code = num(err.get("code"))
            subcode = num(err.get("error_subcode"))
        except Exception:
            pass
        finally:
            e.close()
        raise ValueError(f"META_RECONCILE_HTTP_{e.code}_CODE_{code}_SUBCODE_{subcode}") from None


def _expected_manifest(publish_date):
    path = ROOT / "site" / "manifest" / f"{publish_date}.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    slides = data.get("slides")
    caption = data.get("caption")
    return {
        "slides": len(slides) if isinstance(slides, list) else None,
        "caption": caption if isinstance(caption, str) else None,
    }


def _reference_line(caption):
    if not isinstance(caption, str):
        return None
    lines = [line.strip() for line in caption.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def _sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


HISTORICAL_CAPTION_BASELINES = {
    ("2026-12-05", "d5c395af0cc7c1c9fc6a5006fbb0c2cb74eae998b45ea373e19da10dcc9cbde2"): "OWNER_EDITED_HASHTAGS_PRE_2026_12_09",
    ("2026-12-06", "34093917aa42660100229878a8850c5ec513469b0b19d9c3a0abf9986538ad56"): "META_NOTICE_NORMALIZATION_PRE_2026_12_09",
    ("2026-12-08", "27a02427107db678fea5dbe83404e614b2f06ea45dd2e08fb5077a020e04f903"): "OWNER_ACKNOWLEDGED_BUKHARI_6953_VS_1_HADEETHENC_4560_PRE_2026_12_09",
}


def reconcile(query, token, config, fetch=fetch_media):
    base = _graph_base(config)
    rows = query(
        "SELECT post_id, publish_date, state, instagram_media_id, published_at, manifest_sha256 "
        "FROM posts WHERE state='PUBLISHED' ORDER BY publish_date ASC"
    )
    results = []
    mismatches = 0
    for row in rows:
        mid = row.get("instagram_media_id")
        date = row.get("publish_date")
        entry = {
            "post_id": row.get("post_id"),
            "publish_date": date,
            "media_id": mid,
            "published_at": row.get("published_at"),
        }
        try:
            media = fetch(base, token, mid)
            children = (media.get("children") or {}).get("data") or []
            child_count = len(children) if isinstance(children, list) else None
            expected = _expected_manifest(date) or {}
            expected_count = expected.get("slides")
            expected_caption = expected.get("caption")
            meta_caption = media.get("caption")
            ts = media.get("timestamp")
            date_ok = bool(row.get("published_at"))
            if isinstance(ts, str) and row.get("published_at"):
                meta_dt = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                d1_dt = dt.datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
                date_ok = abs((meta_dt - d1_dt).total_seconds()) <= 900
            slides_ok = expected_count is None or child_count is None or child_count == expected_count
            if expected_caption is None:
                caption_ok = True
                caption_exact_ok = True
            else:
                caption_exact_ok = isinstance(meta_caption, str) and meta_caption == expected_caption
                norm = lambda s: "\n".join(line.strip() for line in s.strip().splitlines())
                caption_ok = isinstance(meta_caption, str) and norm(meta_caption) == norm(expected_caption)
            type_ok = media.get("media_type") == "CAROUSEL_ALBUM"
            meta_sha = _sha256_hex(meta_caption) if isinstance(meta_caption, str) else None
            baseline_note = HISTORICAL_CAPTION_BASELINES.get((date, meta_sha)) if (date and meta_sha and not caption_ok) else None
            if type_ok and date_ok and slides_ok and caption_ok:
                status = "MATCH"
            elif type_ok and date_ok and slides_ok and baseline_note:
                status = "MATCH_BASELINE_CAPTION"
            else:
                status = "MISMATCH"
            if status not in {"MATCH", "MATCH_BASELINE_CAPTION"}:
                mismatches += 1
            entry.update(
                status=status,
                media_type=media.get("media_type"),
                media_product_type=media.get("media_product_type"),
                meta_timestamp=ts,
                child_count=child_count,
                expected_slides=expected_count,
                date_ok=date_ok,
                slides_ok=slides_ok,
                caption_ok=caption_ok,
                caption_exact_ok=caption_exact_ok,
                expected_reference_line=_reference_line(expected_caption),
                meta_reference_line=_reference_line(meta_caption),
                expected_caption_sha256=_sha256_hex(expected_caption) if expected_caption is not None else None,
                meta_caption_sha256=meta_sha,
            )
            if baseline_note:
                entry["caption_baseline_note"] = baseline_note
        except Exception as exc:
            mismatches += 1
            entry.update(status="ERROR", reason=str(exc) if str(exc).startswith("META_") else type(exc).__name__)
        results.append(entry)
    return {
        "published_count": len(rows),
        "matched": sum(1 for r in results if r["status"] in {"MATCH", "MATCH_BASELINE_CAPTION"}),
        "mismatches": mismatches,
        "posts": results,
    }


def main():
    token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if not token:
        sys.exit("META_RECONCILE_HOLD: missing META_ACCESS_TOKEN")
    d1_token = secret("CLOUDFLARE_D1_API_TOKEN")
    db = find_db(d1_token)
    config = json.loads((ROOT / "config/publisher_config.json").read_text(encoding="utf-8"))
    report = reconcile(lambda sql, params=None: remote(db, d1_token, sql, params), token, config)
    print("META_RECONCILE " + canonical(report), flush=True)
    if report["mismatches"] != 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
