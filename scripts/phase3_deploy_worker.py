"""Owner-triggered Phase 3 Worker deployment. Creates a new dedicated Worker only."""
import json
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

def probe(base,path,expected,auth=None,method="GET"):
    req=urllib.request.Request(base+path,headers={"Authorization":"Bearer "+auth} if auth else {},method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as response:
            status=response.status
            result=json.load(response)
    except urllib.error.HTTPError as e:
        status=e.code
        result=json.loads(e.read(4096))
    if status!=expected:
        raise SmokeError("Worker probe "+path+" unexpected HTTP "+str(status))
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
        except (SmokeError, urllib.error.URLError, TimeoutError, ValueError):
            if attempt==5:
                raise SmokeError("Worker uploaded but public health is not verified. Check workers.dev route in Dashboard; do not overwrite or delete.") from None
            time.sleep(5)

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
    if any(r.get("id")==NAME for r in existing):
        raise SmokeError("Worker name already exists; no overwrite. Verify existing deployment in dashboard.")
    print("Worker setup: upload new dedicated Worker", flush=True)
    upload(token,db_id,internal)
    worker_api("enable Worker workers.dev route",PATH+"/subdomain",token,"POST",{"enabled":True,"previews_enabled":False})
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
