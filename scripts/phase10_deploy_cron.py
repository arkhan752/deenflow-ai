"""Create only the dedicated read-only Phase 10 cron Worker.
Explicit owner Free-plan confirmation required. Never overwrite any Worker."""
import json,os,secrets,sys,urllib.request,urllib.error
from pathlib import Path
from phase3_cloudflare import api,account_id,secret,SmokeError
from phase3_deploy_worker import NoRedirect
from phase6_seed_d1 import find_db,remote,objects,SQL_OBJECTS
from phase9_daily import expected
ROOT=Path(__file__).resolve().parents[1]
NAME="deenflow-publisher"
PATH="/workers/scripts/"+NAME
CRON="30 2 * * *"
def main():
    if os.environ.get("FREE_PLAN_CONFIRMED")!="true":raise SmokeError("Free-plan and dedicated dry-run Worker authorization required")
    config=json.loads((ROOT/"config/publisher_config.json").read_text())
    if config["mode"]!="DRY_RUN" or config["publishing_enabled"] is not False or config["live_transport_enabled"] is not False or config["cron_utc"]!=CRON:raise SmokeError("Unsafe deployment config")
    worker_token=secret("CLOUDFLARE_WORKER_API_TOKEN")
    db_token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(db_token)
    if objects(remote(db,db_token,SQL_OBJECTS))!=expected():raise SmokeError("Unexpected D1 schema")
    rows=api("/workers/scripts",worker_token)
    if not isinstance(rows,list):raise SmokeError("Worker inventory unverified")
    if any(r.get("id")==NAME for r in rows):raise SmokeError("Dedicated publisher already exists; do not overwrite; inspect deployment and schedules")
    boundary="deenflow-"+secrets.token_hex(24)
    meta={"main_module":"phase10_cron.mjs","compatibility_date":"2026-12-04","bindings":[{"name":"DB","type":"d1","database_id":db}]}
    def part(name,kind,raw,filename=None):
        h='Content-Disposition: form-data; name="'+name+'"'+('; filename="'+filename+'"' if filename else '')
        return ("--"+boundary+"\r\n"+h+"\r\nContent-Type: "+kind+"\r\n\r\n").encode()+raw+b"\r\n"
    body=part("metadata","application/json",json.dumps(meta).encode())
    for name in ("phase10_cron.mjs","phase10_publisher.mjs"):
        body+=part(name,"application/javascript+module",(ROOT/"worker"/name).read_bytes(),name)
    body+=("--"+boundary+"--\r\n").encode()
    req=urllib.request.Request("https://api.cloudflare.com/client/v4/accounts/"+account_id()+PATH,data=body,method="PUT",headers={"Authorization":"Bearer "+worker_token,"Content-Type":"multipart/form-data; boundary="+boundary})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=45) as r:
            result=json.loads(r.read(1048577))
    except urllib.error.HTTPError as e:raise SmokeError("Dedicated Worker upload HTTP "+str(e.code)) from None
    if result.get("success") is not True:raise SmokeError("Dedicated Worker upload unconfirmed")
    settings=api(PATH+"/settings",worker_token)
    bindings=settings.get("bindings",[])
    if len(bindings)!=1 or bindings[0].get("name")!="DB" or bindings[0].get("type")!="d1" or (bindings[0].get("database_id") or bindings[0].get("id"))!=db:raise SmokeError("Unexpected publisher bindings; no schedule installed")
    api(PATH+"/subdomain",worker_token,"POST",{"enabled":False,"previews_enabled":False})
    api(PATH+"/schedules",worker_token,"PUT",[{"cron":CRON}])
    readback=api(PATH+"/schedules",worker_token)
    if [r.get("cron") for r in readback.get("schedules",[])]!=[CRON]:raise SmokeError("Cron readback mismatch")
    print("PHASE10_DRY_CRON_DEPLOY_PASS: 30 2 * * *; DB only; no Meta secrets, publication or live transport")
if __name__=="__main__":
    try:main()
    except SmokeError as e:sys.exit("BLOCKED: "+str(e))
    except Exception:sys.exit("BLOCKED: deployment unconfirmed; inspect dedicated Worker before any retry")
