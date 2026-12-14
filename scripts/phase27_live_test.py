"""Read-only real-source preflight and guarded dynamic selection for first live use."""
import datetime as dt,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","research","topics","editorial","visual"):sys.path.insert(0,str(ROOT/f))
from phase27_approved import available_pairs,seed_for_draft,need
from phase6_registry_plan import history
from topic_engine import load_library,select_daily
from phase9_daily import canonical,sha
from phase14_generation import settings,metadata,writer_payload
from phase27_verification import rights_ok
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
def dynamic_publications(query):
    return query("SELECT p.post_id,p.publish_date FROM posts p JOIN used_ayahs ua ON ua.post_id=p.post_id JOIN used_hadiths uh ON uh.post_id=p.post_id WHERE p.state='PUBLISHED' AND p.instagram_media_id IS NOT NULL AND EXISTS(SELECT 1 FROM execution_logs e WHERE e.stage IN ('PHASE14_PRIVATE_GENERATION','DAILY_BACKUP_DRAFT') AND e.outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(e.detail,'$.date')=p.publish_date AND json_extract(e.detail,'$.topic_id')=p.topic_id AND json_extract(e.detail,'$.source_metadata.ayah_id')=ua.ayah_id AND json_extract(e.detail,'$.source_metadata.hadith_provider_id')=uh.source_record_id AND json_extract(e.detail,'$.source_pair_origin') IS NOT NULL)")
def preferred_map(query,base,date):
    pairs=available_pairs(query,base)
    normal={}
    dynamic={}
    for topic,seed in pairs:
        normal.setdefault(topic,seed)
        if seed.get("approval_id"):dynamic.setdefault(topic,seed)
    if not dynamic or dynamic_publications(query):return normal
    enabled={r["topic_id"] for r in query("SELECT topic_id FROM topics WHERE enabled=1")}
    lib=[{**t,"enabled":t["topic_id"] in enabled and t["topic_id"] in dynamic} for t in load_library()]
    pick=select_daily(date,lib,history(query),"phase9-"+date,history_complete=True)
    # Respect topic/concept cooldown and the existing date lock; normal stock remains fallback.
    return dynamic if pick["status"]=="SELECTED" else normal
def preflight(query):
    from phase15_review import exact_sources,summaries,critic_payload
    from phase14_generation import ce
    from phase21_pilot import launch_qualified
    from caption_format import format_reader_caption
    from zoneinfo import ZoneInfo
    today=dt.datetime.now(ZoneInfo("Asia/Kolkata")).date()
    occupied=query("SELECT publish_date,state FROM posts WHERE publish_date>=? ORDER BY publish_date",[today.isoformat()])
    taken={x["publish_date"] for x in occupied}
    date=today+dt.timedelta(days=1)
    for _ in range(8):
        if date.isoformat() not in taken:break
        date+=dt.timedelta(days=1)
    else:raise RuntimeError("NO_FREE_DATE")
    day=date.isoformat();base=settings()["candidate_seeds"]
    need(rights_ok(query) and launch_qualified(query),"RIGHTS_OR_LAUNCH_HOLD")
    preferred=preferred_map(query,base,day)
    enabled={r["topic_id"] for r in query("SELECT topic_id FROM topics WHERE enabled=1")}
    lib=[{**t,"enabled":t["topic_id"] in enabled and t["topic_id"] in preferred} for t in load_library()]
    pick=select_daily(day,lib,history(query),"phase9-"+day,history_complete=True)
    need(pick["status"]=="SELECTED","NO_ELIGIBLE_SLOT")
    topic=pick["selected_topic"];seed=preferred[topic["topic_id"]]
    need(bool(seed.get("approval_id")),"NO_DYNAMIC_SELECTION")
    d={"topic_id":topic["topic_id"],"source_metadata":seed["verified_source_metadata"],"source_pair_origin":seed["approval_id"]}
    need(seed_for_draft(query,base,d)==seed,"DYNAMIC_BINDING")
    q,h=exact_sources(d,seed)
    need(metadata(q,h,seed["ayah_id"],seed["hadith_provider_id"],seed)==d["source_metadata"],"SOURCE_HASH")
    payload=writer_payload(topic,seed)
    need(seed["brief"] in payload["messages"][1]["content"] and bool(seed.get("scholar_guardrails") or seed.get("automated_evidence_guardrails")),"WRITER_GUARDRAILS")
    # Synthetic writer is used ONLY to exercise critic payload binding and caption schema.
    d["writer"]=ce.fixture_writer()
    notes=summaries(d,seed)
    critic=critic_payload(d,seed,notes)
    need(seed["brief"] in critic["messages"][1]["content"] and any(k in critic["messages"][1]["content"] for k in ("scholar_guardrails","automated_evidence_guardrails")),"CRITIC_GUARDRAILS")
    caption=format_reader_caption(d["writer"],q,{**h,"reference":seed["collection_reference"],"canonical_id":seed["canonical_id"]})
    need(bool(caption),"CAPTION_SCHEMA")
    return {"next_free_date":day,"dynamic_topic":topic["topic_id"],"ayah_id":seed["ayah_id"],"canonical_id":seed["canonical_id"],"source_binding":"PASS","guardrail_binding":"PASS","caption_schema":"PASS","existing_reservations_unchanged":True,"actual_publication":False,"ai_calls":0}
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    print("PHASE27 DYNAMIC_PREFLIGHT "+canonical(preflight(lambda sql,params=None:remote(db,token,sql,params))),flush=True)
if __name__=="__main__":main()
