"""Read-only operating readiness report; never approves sources or publishes.
Check future candidate availability, tomorrow's exact reservation, and uncertain uploads.
"""
import datetime as dt,json,sys
from zoneinfo import ZoneInfo
from phase9_daily import canonical,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase14_generation import settings
from phase23_source_library import eligible_topics
from phase21_pilot import launch_qualified,policy
from phase6_registry_plan import history
from topic_engine import select_daily,load_library
def report(query,now):
    policy()
    local=now.astimezone(ZoneInfo("Asia/Kolkata"))
    today=local.date()
    tomorrow=(today+dt.timedelta(days=1)).isoformat()
    seeds=settings()["candidate_seeds"]
    from phase27_approved import available_pairs
    eligible=available_pairs(query,seeds)
    hist=history(query)
    rows=query("SELECT publish_date,state,post_id,manifest_sha256 FROM posts WHERE publish_date IN (?,?) ORDER BY publish_date",[today.isoformat(),tomorrow])
    current=next((r["state"] for r in rows if r["publish_date"]==today.isoformat()),"MISSING")
    next_state=next((r["state"] for r in rows if r["publish_date"]==tomorrow),"MISSING")
    rights=query("SELECT source_id,rights_status,social_media_allowed,roman_script_allowed,commercial_allowed FROM source_registry WHERE source_id IN (?,?,?)",["tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"])
    source_ok=len(rights)==3 and all(r["rights_status"]=="APPROVED" and r["social_media_allowed"]==1 and r["roman_script_allowed"]==0 and r["commercial_allowed"]==0 for r in rights)
    qualified=launch_qualified(query)
    warnings=[]
    if len(eligible)<14:warnings.append("SOURCE_STOCK_LOW_14_DAY_BUFFER")
    if local.hour>=22 and next_state!="READY":warnings.append("NEXT_DATE_NOT_READY")
    if local.hour>=12 and current!="PUBLISHED":warnings.append("TODAY_PUBLICATION_MISSING")
    if any(r["state"] in ("PUBLISHING","PUBLISH_UNCERTAIN") for r in hist):warnings.append("UNRESOLVED_PUBLICATION")
    if not source_ok:warnings.append("SOURCE_RIGHTS_CHANGED")
    if not qualified:warnings.append("LAUNCH_EVIDENCE_MISSING")
    return {"today":today.isoformat(),"today_state":current,"tomorrow":tomorrow,"tomorrow_state":next_state,"verified_unused_pairs":len(eligible),"scoped_automatic_release_enabled":qualified,"unrestricted_certified":False,"source_rights_verbatim_noncommercial":source_ok,"warnings":warnings}
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    r=report(query,dt.datetime.now(dt.timezone.utc))
    print("OPERATIONS_AUDIT "+canonical(r),flush=True)
    if r["warnings"]:raise SmokeError("OPERATIONS_ATTENTION_REQUIRED")
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("OPERATIONS HOLD "+type(e).__name__)
