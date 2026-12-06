"""Run all six modules; discovery cannot grant production eligibility."""
import datetime as dt,json,sys
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","topics","editorial","scripts"):sys.path.insert(0,str(ROOT/folder))
from phase3_cloudflare import secret,SmokeError
from phase6_seed_d1 import find_db,remote
from phase9_daily import canonical
from phase27_discovery import discover
from phase27_verification import verify,rights_ok
from phase27_relevance import triage
from phase27_database import put
from phase27_inventory import inventory
from phase27_monitor import summary
def settings():
    c=json.loads((ROOT/"config/phase27_source_discovery.json").read_text())
    if c["enabled"] is not True or c["mode"]!="CANDIDATE_ONLY" or not 1<=c["max_new_candidates"]<=5 or not 1<=c["max_category_requests"]<=3 or not 1<=c["page_size"]<=20 or not 1<=c["minimum_verified_inventory"]<=c["max_pending_candidates"]<=90:raise SmokeError("DISCOVERY_POLICY")
    return c
def run(query,day,cfg,discover_fn=discover,verify_fn=verify):
    if not rights_ok(query):raise SmokeError("SOURCE_RIGHTS_HOLD")
    stock=inventory(query,cfg);found=[];saved=errors=0
    if stock["needs_replenishment"]:
        bounded={**cfg,"max_new_candidates":min(cfg["max_new_candidates"],cfg["max_pending_candidates"]-stock["pending_review"])}
        found=discover_fn(bounded,day,stock["blocked_ayahs"],stock["blocked_hadiths"])
        for c in found:
            try:
                e=verify_fn(c,query);status=triage(c,e,cfg)
            except Exception:
                e={};status="HOLD_SOURCE_VERIFICATION";errors+=1
            saved+=int(put(query,c,e,status))
    result=summary(inventory(query,cfg),len(found),saved,errors,cfg["minimum_verified_inventory"])
    print("PHASE27 "+canonical(result),flush=True)
    return result
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params),dt.datetime.now(ZoneInfo("Asia/Kolkata")).date(),settings())
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE27 HOLD "+type(e).__name__)
