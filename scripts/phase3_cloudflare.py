"""Manual Phase 3 cloud smoke tests; no Instagram calls, no secret or response logging."""
import argparse
import base64
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://api.cloudflare.com/client/v4/accounts/"
MODELS = {
    "writer": "@cf/openai/gpt-oss-20b",
    "critic": "@cf/meta/llama-4-scout-17b-16e-instruct",
    "image": "@cf/black-forest-labs/flux-1-schnell",
}
TABLES = {"topics","used_ayahs","used_hadiths","posts","reservations","source_registry","verification_logs","execution_logs"}

class SmokeError(Exception):
    pass

def secret(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise SmokeError("Missing GitHub secret: " + name)
    return value

def account_id():
    account = secret("CLOUDFLARE_ACCOUNT_ID")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
        raise SmokeError("CLOUDFLARE_ACCOUNT_ID must be exactly 32 hexadecimal characters; copy Account ID from Cloudflare dashboard, not a token, URL, Zone ID or D1 UUID. Secret value not logged.")
    return account

def preflight():
    account_id()
    secret("CLOUDFLARE_API_TOKEN")
    secret("CLOUDFLARE_D1_API_TOKEN")
    print("Preflight PASS: Account ID format valid and both token secrets present; no API call made.")

def text_response(result):
    if not isinstance(result, dict):
        return None
    value = result.get("response")
    if isinstance(value, str) and value.strip():
        return value
    for item in result.get("choices", []):
        if isinstance(item, dict):
            message = item.get("message") or {}
            if isinstance(message, dict) and isinstance(message.get("content"), str) and message["content"].strip():
                return message["content"]
    return None

def api(path, token, method="GET", data=None):
    account = account_id()
    request = urllib.request.Request(
        BASE + account + path,
        data=None if data is None else json.dumps(data).encode("utf-8"),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise SmokeError("Response exceeded safety limit")
        result = json.loads(raw)
    except urllib.error.HTTPError as e:
        raise SmokeError("Cloudflare HTTP " + str(e.code) + "; inspect permissions, quota, and model availability in dashboard; no retry") from None
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise SmokeError("Network or JSON response failure; no retry") from None
    if not isinstance(result, dict) or result.get("success") is not True or "result" not in result:
        raise SmokeError("Cloudflare API did not confirm success")
    return result["result"]

def ai_test():
    token = secret("CLOUDFLARE_API_TOKEN")
    for role in ("writer", "critic"):
        result = api("/ai/run/" + MODELS[role], token, "POST",
                     {"messages":[{"role":"user","content":"Reply with a short neutral sentence about a blue square. This is a software connectivity test."}], "max_tokens":256, "stream":False})
        response = text_response(result)
        if not isinstance(response, str) or not response.strip():
            raise SmokeError(role + " response missing or empty")
        print(role + " API PASS (nonempty text)")
    result = api("/ai/run/" + MODELS["image"], token, "POST",
                 {"prompt":"A plain blue geometric square on an off-white background, no words, no people.", "steps":1})
    try:
        image = base64.b64decode(result["image"], validate=True)
    except (KeyError, TypeError, ValueError):
        raise SmokeError("Image response is not valid Base64") from None
    if not (image.startswith(b"\xff\xd8\xff") or image.startswith(b"\x89PNG\r\n\x1a\n") or (image.startswith(b"RIFF") and image[8:12] == b"WEBP")):
        raise SmokeError("Unrecognized image signature")
    print("FLUX API PASS (Base64 decoded, image signature verified; image not retained)")

def query(db_id, token, sql):
    result = api("/d1/database/" + db_id + "/query", token, "POST", {"sql":sql})
    if not isinstance(result, list) or not result or any(not isinstance(r, dict) or r.get("success") is not True for r in result):
        raise SmokeError("D1 query did not confirm success")
    return result[-1].get("results", [])

def d1_test(initialize=False):
    token = secret("CLOUDFLARE_D1_API_TOKEN")
    # Name-scoped lookup; creation is explicitly requested by the workflow input.
    result = api("/d1/database?name=deenflow-db&per_page=100", token)
    if not isinstance(result, list):
        raise SmokeError("Unexpected D1 list response")
    matches = [d for d in result if d.get("name") == "deenflow-db"]
    if len(matches) > 1:
        raise SmokeError("Multiple exact database names; resolve manually")
    if not matches:
        db = api("/d1/database", token, "POST", {"name":"deenflow-db"})
        if db.get("name") != "deenflow-db":
            raise SmokeError("D1 create response name mismatch")
    else:
        db = matches[0]
    db_id = db.get("uuid", "")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", db_id):
        raise SmokeError("Missing or invalid D1 database ID")
    if query(db_id, token, "SELECT 1 AS ok") != [{"ok":1}]:
        raise SmokeError("D1 SELECT smoke test failed")
    print("D1 deenflow-db exists and SELECT 1 PASS (ID not logged)")
    if not initialize:
        return
    existing = {r["name"] for r in query(db_id, token, "SELECT name FROM sqlite_master WHERE type='table' AND name NOT GLOB 'sqlite_*' AND name NOT GLOB '_cf_*'")}
    if existing:
        if existing in (TABLES, TABLES | {"topic_concepts","topic_selection_runs","post_topic_metadata","hadith_alias_registry"}, TABLES | {"topic_concepts","topic_selection_runs","post_topic_metadata","hadith_alias_registry","editorial_drafts","editorial_relationships"}, TABLES | {"topic_concepts","topic_selection_runs","post_topic_metadata","hadith_alias_registry","editorial_drafts","editorial_relationships","daily_generation_runs","dry_run_reservations"}):
            verify_schema(db_id, token)
            print("D1 existing schema verified; no migration repeated.")
            return
        raise SmokeError("Database contains unexpected or incomplete tables; review manually. No destructive reset.")
    schema = Path(__file__).resolve().parents[1] / "db/migrations/0001_initial.sql"
    # Split SQL safely using SQLite's completeness parser, including trigger bodies.
    pending = ""
    for line in schema.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.lstrip().startswith("--"):
            continue
        pending += line
        if sqlite3.complete_statement(pending):
            query(db_id, token, pending)
            pending = ""
    if pending.strip():
        raise SmokeError("Incomplete SQL statement")
    verify_schema(db_id, token)
    print("D1 initial schema: all eight tables verified. No production rows inserted.")

def verify_schema(db_id, token):
    schema = Path(__file__).resolve().parents[1] / "db/migrations/0001_initial.sql"
    with sqlite3.connect(":memory:") as local:
        local.executescript(schema.read_text(encoding="utf-8"))
        sql = "SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT GLOB 'sqlite_*' AND name NOT GLOB '_cf_*'"
        expected = {(r[0], r[1]): " ".join(r[2].split()) for r in local.execute(sql)}
    actual = {(r["type"], r["name"]): " ".join(r["sql"].split()) for r in query(db_id, token, sql)}
    if any(actual.get(k) != v for k,v in expected.items()):
        raise SmokeError("Remote schema definition mismatch; review manually, no reset.")
    print("D1 schema definitions, indexes and triggers PASS")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["preflight","ai","d1","d1_initialize","ai_d1"])
    args = parser.parse_args()
    if args.mode == "preflight":
        preflight()
        return
    if os.environ.get("FREE_PLAN_CONFIRMED", "").strip().lower() not in ("true", "free_confirmed"):
        raise SmokeError("Confirm Workers Free plan and remaining quotas before any cloud call")
    if args.mode == "ai_d1":
        ai_test()
        d1_test(True)
    elif args.mode == "ai":
        ai_test()
    else:
        d1_test(args.mode == "d1_initialize")

if __name__ == "__main__":
    try:
        main()
    except SmokeError as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        sys.exit(1)
    except Exception:
        print("BLOCKED: unexpected response or setup error; no raw response logged", file=sys.stderr)
        sys.exit(1)
