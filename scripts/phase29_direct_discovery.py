"""Bounded targeted source discovery. No approval and no source prose persisted."""
import datetime as dt,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","research","topics","editorial"):sys.path.insert(0,str(ROOT/f))
from phase29_direct_approval import TOPICS,explicit_quote,eligible
from phase27_source_discovery import settings
from phase27_inventory import inventory
from phase27_discovery import discover
from phase27_verification import rights_ok,verify
from phase27_database import put
from phase27_relevance import triage
from phase14_generation import quran,hadith
from hadith_source import fetch_pair,sahih_gate
from phase9_daily import canonical,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote

def run(query,day):
    if not rights_ok(query):raise SmokeError("SOURCE_RIGHTS_HOLD")
    cfg=settings();stock=inventory(query,cfg)
    out={"leads":0,"matched_full_quote":0,"queued":0,"held":0}
    if stock["needs_replenishment"]:
        limit=min(2,cfg["max_pending_candidates"]-stock["pending_review"])
        from phase29_recitation import collect
        from source_common import SourceError
        try:
            out["recitation"]=collect(query,stock,limit)
            limit-=out["recitation"]["stored"]
        except SourceError:
            out["recitation"]={"status":"PROVIDER_UNAVAILABLE"}
        if limit<=0:
            print("PHASE29 TARGETED_DISCOVERY "+canonical(out),flush=True)
            return out
        sub={**cfg,"topics":[r for r in cfg["topics"] if r["topic_id"] in TOPICS],"max_new_candidates":limit}
        leads=discover(sub,day,set(stock["blocked_ayahs"]),set(stock["blocked_hadiths"]))
        out["leads"]=len(leads)
        for c in leads:
            try:
                if not eligible(c):continue
                q=quran(*map(int,c["ayah_id"].split(":")));h=hadith(c["hadith_provider_id"])
                ar=fetch_pair(c["hadith_provider_id"]);sahih_gate(ar)
                if ar["id"]!=h["id"] or ar["urdu"]!=h["urdu"] or ar["grade"]!=h["grade"] or ar["attribution"]!=h["attribution"] or ar["reference"]!=h["reference"] or not explicit_quote(q["arabic"],ar["arabic"]):
                    out["held"]+=1;continue
                out["matched_full_quote"]+=1
                ev=verify(c,query,qfetch=lambda *_:q,hfetch=lambda *_:h)
                out["queued"]+=int(put(query,c,ev,triage(c,ev,cfg)))
            except Exception:out["held"]+=1
    print("PHASE29 TARGETED_DISCOVERY "+canonical(out),flush=True)
    return out
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params),dt.datetime.now(dt.timezone.utc).date())
if __name__=="__main__":main()
