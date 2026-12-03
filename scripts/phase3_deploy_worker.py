"""Phase 3 deployment and read-only recovery. Never overwrites an existing Worker."""
import json
from email import policy
from email.parser import BytesParser
import os
import re
import secrets
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path
from phase3_cloudflare import api, account_id, secret, verify_schema, SmokeError

NAME = "deenflow-phase3"
PATH = "/workers/scripts/" + NAME

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def worker_api(stage, path, token, method="GET", data=None):
    print("Worker setup: " + stage, flush=True)
    try:
        result = api(path, token, method, data)
    except SmokeError as exc:
        if stage == "account subdomain lookup" and str(exc).startswith("Cloudflare HTTP 404"):
            raise SmokeError("Account workers.dev subdomain lookup returned HTTP 404. Register or confirm the account subdomain in Cloudflare Workers & Pages, and verify that the Worker token is scoped to the same account with Workers Scripts Edit. No Worker uploaded.") from None
        raise SmokeError(stage + " failed: " + str(exc)) from None
    print("Worker setup PASS: " + stage, flush=True)
    return result

def upload(token, db_id, internal):
    boundary = "deenflow-" + secrets.token_hex(24)
    meta = {"main_module":"index.mjs","compatibility_date":"2026-12-03","bindings":[
        {"name":"DB","type":"d1","database_id":db_id},
        {"name":"INTERNAL_APP_SECRET","type":"secret_text","text":internal}
    ]}
    code = (Path(__file__).resolve().parents[1]/"worker/index.mjs").read_bytes()
    def part(name, ctype, body, filename=None):
        disposition = 'Content-Disposition: form-data; name="' + name + '"'
        if filename:
            disposition += '; filename="' + filename + '"'
        return ("--"+boundary+"\r\n"+disposition+"\r\nContent-Type: "+ctype+"\r\n\r\n").encode()+body+b"\r\n"
    body = part("metadata","application/json",json.dumps(meta).encode()) + part("index.mjs","application/javascript+module",code,"index.mjs") + ("--"+boundary+"--\r\n").encode()
    req = urllib.request.Request("https://api.cloudflare.com/client/v4/accounts/"+account_id()+PATH,
        data=body,headers={"Authorization":"Bearer "+token,"Content-Type":"multipart/form-data; boundary="+boundary},method="PUT")
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=60) as resp:
            result=json.load(resp)
    except urllib.error.HTTPError as e:
        raise SmokeError("Worker upload HTTP "+str(e.code)+"; inspect Worker Scripts permission and account status. No raw response logged.") from None
    if result.get("success") is not True:
        raise SmokeError("Worker upload not confirmed; inspect dashboard before retry")
    print("Worker upload confirmed (D1 and encrypted secret bindings configured)")

def get_db():
    token=secret("CLOUDFLARE_D1_API_TOKEN")
    rows=api("/d1/database?name=deenflow-db&per_page=100",token)
    found=[r for r in rows if r.get("name")=="deenflow-db"]
    if len(found)!=1:
        raise SmokeError("Exactly one initialized deenflow-db is required")
    db_id=found[0].get("uuid","")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",db_id):
        raise SmokeError("Invalid D1 UUID")
    verify_schema(db_id,token)
    return db_id

def match_script(raw, content_type, expected):
    if content_type.lower().startswith("multipart/"):
        msg=BytesParser(policy=policy.default).parsebytes(
            ("Content-Type: "+content_type+"\r\nMIME-Version: 1.0\r\n\r\n").encode()+raw)
        parts=list(msg.iter_parts())
        return len(parts)==1 and parts[0].get_payload(decode=True)==expected
    return raw==expected

def verify_existing(token, db_id):
    print("Worker recovery: checking exact deployed code and bindings",flush=True)
    req=urllib.request.Request("https://api.cloudflare.com/client/v4/accounts/"+account_id()+PATH+"/content/v2",
        headers={"Authorization":"Bearer "+token})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as response:
            raw=response.read(1024*1024+1)
            content_type=response.headers.get("Content-Type","")
    except urllib.error.HTTPError as e:
        raise SmokeError("Existing Worker content readback HTTP "+str(e.code)) from None
    expected=(Path(__file__).resolve().parents[1]/"worker/index.mjs").read_bytes()
    if len(raw)>1024*1024 or not match_script(raw,content_type,expected):
        raise SmokeError("Existing Worker code does not exactly match repository module; no overwrite and no secret sent.")
    settings=worker_api("read existing Worker bindings",PATH+"/settings",token)
    bindings=settings.get("bindings",[])
    db=[b for b in bindings if b.get("name")=="DB" and b.get("type")=="d1" and (b.get("database_id") or b.get("id"))==db_id]
    sec=[b for b in bindings if b.get("name")=="INTERNAL_APP_SECRET" and b.get("type")=="secret_text"]
    if len(db)!=1 or len(sec)!=1 or len(bindings)!=2:
        raise SmokeError("Existing Worker bindings differ from expected; no changes made.")
    print("Worker recovery PASS: exact code and expected bindings verified",flush=True)

def probe(base,path,expected,auth=None,method="GET"):
    headers={"User-Agent":"DeenFlow-Phase3-HealthCheck/1.0","Accept":"application/json"}
    if auth: headers["Authorization"]="Bearer "+auth
    req=urllib.request.Request(base+path,headers=headers,method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=15) as response:
            status=response.status
            raw=response.read(32769)
    except urllib.error.HTTPError as e:
        status=e.code
        raw=e.read(32769)
    if status!=expected:
        marker=re.search(rb"(?:error code[: ]+|Error\s+)(1010|1000|1003|1016|1020|1101|1102|1033)",raw,re.I)
        hint=("; Cloudflare error "+marker.group(1).decode()) if marker else ""
        raise SmokeError("Worker probe "+path+" unexpected HTTP "+str(status)+hint)
    if len(raw)>32768:
        raise SmokeError("Worker probe response exceeds safety limit")
    try: result=json.loads(raw)
    except ValueError:
        raise SmokeError("Worker probe "+path+" HTTP "+str(status)+" but response was not JSON") from None
    return result

def verify_health(base):
    # Retry only unauthenticated read-only GET during route propagation.
    for attempt in range(6):
        try:
            health=probe(base,"/health",200)
            if health!={"service":NAME,"mode":"DRY_RUN","publishing":False}:
                raise SmokeError("Unexpected public health response")
            print("Worker setup PASS: public health", flush=True)
            return
        except (SmokeError, urllib.error.URLError, TimeoutError, ValueError) as exc:
            detail=str(exc) if isinstance(exc,SmokeError) else type(exc).__name__
            print("Public health attempt "+str(attempt+1)+": "+detail,flush=True)
            if attempt==5:
                raise SmokeError("Public health not verified: "+detail+"; no overwrite or delete.") from None
            time.sleep(10)

def main():
    if os.environ.get("FREE_PLAN_CONFIRMED","").strip().lower()!="true":
        raise SmokeError("Confirm Workers Free and remaining quota before deployment")
    token=secret("CLOUDFLARE_WORKER_API_TOKEN")
    internal=secret("INTERNAL_APP_SECRET")
    if len(internal)<32 or len(internal)>512 or not internal.isascii() or any(x.isspace() for x in internal):
        raise SmokeError("INTERNAL_APP_SECRET must be a private random ASCII value of 32–512 characters without spaces")
    print("Worker setup: verify initialized D1 schema", flush=True)
    db_id=get_db()
    domain=worker_api("account subdomain lookup","/workers/subdomain",token).get("subdomain","")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",domain):
        raise SmokeError("Set up your workers.dev subdomain in Cloudflare Dashboard first")
    existing=worker_api("list existing Worker scripts","/workers/scripts",token)
    if not isinstance(existing,list):
        raise SmokeError("Cannot verify existing Worker names")
    verify_only=os.environ.get("VERIFY_ONLY","").lower()=="true"
    if any(r.get("id")==NAME for r in existing):
        print("Existing dedicated Worker found; read-only verification, no overwrite.",flush=True)
        verify_existing(token,db_id)
    else:
        if verify_only:
            raise SmokeError("Worker not found; read-only mode does not create resources")
        print("Worker setup: upload new dedicated Worker", flush=True)
        upload(token,db_id,internal)
        worker_api("enable Worker workers.dev route",PATH+"/subdomain",token,"POST",{"enabled":True,"previews_enabled":False})
    route=worker_api("read Worker workers.dev route",PATH+"/subdomain",token)
    if route.get("enabled") is not True:
        raise SmokeError("Worker route is disabled. Enable existing workers.dev route in dashboard; no overwrite.")
    base="https://"+NAME+"."+domain+".workers.dev"
    print("Worker setup: verify public health before authenticated probes", flush=True)
    verify_health(base)
    probe(base,"/internal/status",401)
    status=probe(base,"/internal/status",200,internal)
    if status.get("database")!="READY" or status.get("publishing") is not False:
        raise SmokeError("Authenticated D1 readiness check failed")
    probe(base,"/internal/history?kind=ayah&limit=1",200,internal)
    probe(base,"/internal/reserve",423,internal,"POST")
    print("Worker live PASS: health, unauthorized rejection, D1 status, history, and reservation lock.")
    print("Public Worker URL: "+base)

if __name__=="__main__":
    try: main()
    except SmokeError as exc:
        print("BLOCKED: "+str(exc),file=sys.stderr);sys.exit(1)
    except Exception:
        print("BLOCKED: deployment or probe incomplete; review dashboard before retry. No raw response logged.",file=sys.stderr);sys.exit(1)
