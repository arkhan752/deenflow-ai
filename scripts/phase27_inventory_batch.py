"""One bounded public-lead batch; verify pinned records, never grant publication approval."""
import json,re,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research"):sys.path.insert(0,str(ROOT/f))
from phase27_source_discovery import settings
from phase27_inventory import inventory
from phase27_database import put,queue
from phase27_verification import verify,rights_ok
from phase9_daily import canonical,sha,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
def run(query,cfg,leads,verify_fn=verify):
    if not rights_ok(query):raise SmokeError("RIGHTS_HOLD")
    if not 1<=len(leads)<=24:raise SmokeError("LEAD_BATCH_LIMIT")
    stock=inventory(query,cfg);rules={r["topic_id"]:r for r in cfg["topics"]}
    chosen=[]
    for lead in leads:
        t,a,h=lead["topic_id"],lead["ayah_id"],lead["hadith_provider_id"]
        if t not in rules or not re.fullmatch(r"[1-9][0-9]{0,2}:[1-9][0-9]{0,2}",a) or not re.fullmatch(r"[1-9][0-9]{0,8}",h):raise SmokeError("LEAD_SCHEMA")
        if lead["provider_url"]!="https://hadeethenc.com/en/browse/hadith/"+h or lead["quran_url"]!="https://quran.com/"+a.replace(":","/"):raise SmokeError("LEAD_URL")
        if a in stock["blocked_ayahs"] or h in stock["blocked_hadiths"]:continue
        if len(chosen)+stock["pending_review"]>=cfg["max_pending_candidates"]:break
        c={"topic_id":t,"ayah_id":a,"hadith_provider_id":h,"category_id":rules[t]["category_id"],"matched_keywords":[],"discovery_method":"PUBLIC_REFERENCE_RESEARCH","research_lead":{"canonical_id":lead["canonical_lead"],"provider_url":lead["provider_url"],"quran_url":lead["quran_url"],"brief":lead["brief"]}}
        chosen.append(c);stock["blocked_ayahs"].add(a);stock["blocked_hadiths"].add(h)
    def check(c):
        try:
            ev=verify_fn(c,query)
            match=ev.get("canonical_id")==c["research_lead"]["canonical_id"]
            status="HOLD_QUALIFIED_RELIGIOUS_REVIEW" if match else "HOLD_CANONICAL_REFERENCE"
            return c,ev,status
        except Exception:
            return c,{},"HOLD_SOURCE_VERIFICATION"
    counts={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for c,ev,status in pool.map(check,chosen):
            if put(query,c,ev,status):
                counts[status]=counts.get(status,0)+1
                print("PHASE27 BATCH_CANDIDATE "+c["hadith_provider_id"]+" "+status,flush=True)
    result={"selected":len(chosen),"saved":sum(counts.values()),"statuses":counts,"source_verified":sum(v for k,v in counts.items() if k!="HOLD_SOURCE_VERIFICATION"),"production_approved":0,"verified_unused":inventory(query,cfg)["verified_unused"]}
    print("PHASE27 INVENTORY_BATCH "+canonical(result),flush=True)
    return result
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    cfg=json.loads((ROOT/"config/phase27_inventory_leads.json").read_text())
    if cfg["scope"]!="RESEARCHED_PUBLIC_LEADS_ONLY":raise SmokeError("LEAD_SCOPE")
    run(lambda sql,params=None:remote(db,token,sql,params),settings(),cfg["records"])
if __name__=="__main__":main()
