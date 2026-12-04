"""One isolated, unpublished Meta carousel probe. No media_publish endpoint.
Uses previously public synthetic, explicitly non-scriptural fixtures only.
"""
import json,os,re,sys,time,urllib.parse,urllib.request,urllib.error
from pathlib import Path
from phase9_daily import verify_hosting,config as daily_config,canonical,sha,SmokeError
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
from phase10_meta_preflight import NoRedirect
ROOT=Path(__file__).resolve().parents[1]
RUN_KEY="PHASE10-UNPUBLISHED-CONTAINER-PROBE-V1"
def require(ok,code):
    if not ok:raise SmokeError(code)
def run(query,graph,manifest,ig,wait=time.sleep):
    require(manifest.get("kind")=="SYNTHETIC" and manifest.get("publishable") is False and manifest.get("status")=="DRY_RUN" and manifest.get("source_ids")==["FIXTURE-Q","FIXTURE-H"],"PROBE_FIXTURE")
    rows=manifest.get("slides",[])
    require([r["position"] for r in rows]==list(range(1,6)),"PROBE_ORDER")
    account=graph("GET",ig,{"fields":"id,username"})
    require(str(account.get("id"))==ig and bool(account.get("username")),"PROBE_ACCOUNT")
    limit=graph("GET",ig+"/content_publishing_limit",{"fields":"config,quota_usage"})
    data=limit.get("data",[])
    require(len(data)==1 and type(data[0].get("quota_usage")) is int and type(data[0].get("config",{}).get("quota_total")) is int and 0<=data[0]["quota_usage"]<data[0]["config"]["quota_total"],"PROBE_QUOTA")
    # Atomic one-shot admission before ANY write to Meta. Never retry an uncertain attempt.
    result=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'PHASE10_PROBE','STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE10_PROBE') RETURNING run_id",[RUN_KEY,sha(canonical(manifest).encode()),RUN_KEY])
    require(result==[{"run_id":RUN_KEY}],"PROBE_ALREADY_ATTEMPTED")
    def create(params):
        obj=graph("POST",ig+"/media",params);id=str(obj.get("id",""))
        require(re.fullmatch(r"[0-9]{1,32}",id) is not None,"PROBE_CONTAINER_ID")
        return id
    def ready(id):
        for i in range(5):
            state=graph("GET",id,{"fields":"status_code"}).get("status_code")
            if state=="FINISHED":return
            require(state=="IN_PROGRESS","PROBE_CONTAINER_STATUS")
            if i<4:wait(5)
        raise SmokeError("PROBE_CONTAINER_TIMEOUT")
    children=[]
    for row in rows:
        id=create({"image_url":row["url"],"is_carousel_item":"true"})
        ready(id);children.append(id)
    require(len(set(children))==5,"PROBE_DUPLICATE_CHILD")
    parent=create({"media_type":"CAROUSEL","children":",".join(children),"caption":"Sirf azmaishi namoona. DeenFlow AI technical test."})
    ready(parent)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE10_PROBE','CONTAINER_READY',?)",[RUN_KEY,canonical({"children":5,"published":False})])
    print("PHASE10_CONTAINER_PROBE_PASS: five child containers and parent FINISHED; no publication")
def main():
    daily_config()
    c=json.loads((ROOT/"config/publisher_config.json").read_text())
    require(c["mode"]=="DRY_RUN" and c["publishing_enabled"] is False and c["live_transport_enabled"] is False and c["login_mode"]=="UNIFIED_LOGIN" and c["graph_host"]=="https://graph.facebook.com","PROBE_MODE")
    require(os.environ.get("ALLOW_UNPUBLISHED_PROBE")=="true","PROBE_OWNER_GATE")
    token=os.environ.get("META_ACCESS_TOKEN","").strip();ig=os.environ.get("META_IG_USER_ID","").strip()
    require(bool(token) and re.fullmatch(r"[0-9]{1,32}",ig) is not None and re.fullmatch(r"v[0-9]{2}\.0",c["graph_version"]) is not None,"PROBE_CONFIG")
    manifest=verify_hosting("2026-12-05")
    db_token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(db_token)
    query=lambda sql,params=None:remote(db,db_token,sql,params)
    base="https://graph.facebook.com/"+c["graph_version"]+"/"
    def graph(method,path,params):
        require((method=="POST" and path==ig+"/media") or (method=="GET" and re.fullmatch(r"[0-9]{1,32}(?:/content_publishing_limit)?",path) is not None),"PROBE_PATH")
        data=urllib.parse.urlencode(params).encode()
        url=base+path+("?"+data.decode() if method=="GET" else "")
        req=urllib.request.Request(url,data=data if method=="POST" else None,method=method,headers={"Authorization":"Bearer "+token,"Content-Type":"application/x-www-form-urlencoded","Accept":"application/json"})
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as r:
                raw=r.read(32769);require(r.status==200 and len(raw)<=32768,"PROBE_RESPONSE")
                obj=json.loads(raw);require(isinstance(obj,dict) and "error" not in obj,"PROBE_GRAPH_ERROR")
                return obj
        except urllib.error.HTTPError as e:
            code="UNKNOWN"
            try:
                value=json.loads(e.read(32769)).get("error",{}).get("code")
                if type(value) is int:code=str(value)
            except Exception:pass
            finally:e.close()
            raise SmokeError("PROBE_HTTP_"+str(e.code)+"_CODE_"+code) from None
    run(query,graph,manifest,ig)
if __name__=="__main__":
    try:main()
    except SmokeError as e:
        # All messages from this module are fixed labels; upstream messages not echoed.
        msg=str(e)
        sys.exit(msg if re.fullmatch(r"PROBE_[A-Z0-9_]+",msg) else "PROBE_HOLD")
    except Exception:sys.exit("PROBE_HOLD: inspect one-shot admission before further action")
