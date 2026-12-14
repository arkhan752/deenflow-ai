"""Read-only production certification audit. Never grants religious approval or publishes."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research"):sys.path.insert(0,str(ROOT/f))
from phase27_approved import approved_pairs,available_pairs,seed_for_draft
from phase27_database import queue
from phase27_verification import rights_ok
from phase14_generation import settings as generation_settings
from phase27_source_discovery import settings
from phase21_pilot import launch_qualified
from phase9_daily import canonical,sha
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
from topic_engine import load_library
def audit(query):
    cfg=settings();base=generation_settings()["candidate_seeds"]
    candidates=queue(query);approved=approved_pairs(query);stock=available_pairs(query,base)
    enabled={r["topic_id"] for r in query("SELECT topic_id FROM topics WHERE enabled=1")}
    stock=[(t,s) for t,s in stock if t in enabled]
    mapped={t["topic_id"] for t in cfg["topics"]}=={t["topic_id"] for t in load_library()}
    published=query("SELECT post_id,publish_date,topic_id FROM posts WHERE state='PUBLISHED' AND instagram_media_id IS NOT NULL ORDER BY publish_date")
    dynamic_live=[]
    for p in published:
        rows=query("SELECT detail FROM execution_logs WHERE stage IN ('PHASE14_PRIVATE_GENERATION','DAILY_BACKUP_DRAFT') AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=? AND json_extract(detail,'$.topic_id')=? ORDER BY log_id DESC LIMIT 1",[p["publish_date"],p["topic_id"]])
        if len(rows)!=1:continue
        d=json.loads(rows[0]["detail"])
        if not d.get("source_pair_origin"):continue
        seed=seed_for_draft(query,base,d)
        if seed and seed.get("approval_id")==d["source_pair_origin"]:
            used_a=query("SELECT ayah_id FROM used_ayahs WHERE post_id=? AND ayah_id=?",[p["post_id"],seed["ayah_id"]])
            used_h=query("SELECT source_record_id FROM used_hadiths WHERE post_id=? AND source_record_id=?",[p["post_id"],seed["hadith_provider_id"]])
            receipts=query("SELECT post_id FROM posts WHERE post_id=? AND state='PUBLISHED' AND instagram_media_id IS NOT NULL AND published_at IS NOT NULL",[p["post_id"]])
            if len(receipts)==1 and len(used_a)==1 and len(used_h)==1:dynamic_live.append(p["post_id"])
    holds={}
    for row in candidates:holds[row["outcome"]]=holds.get(row["outcome"],0)+1
    rights=rights_ok(query);qualified=launch_qualified(query)
    checks={"all_topic_mappings":mapped,"approved_source_rights":rights,"existing_scoped_release_qualified":qualified,"minimum_eligible_stock":len(stock)>=cfg["minimum_verified_inventory"],"actual_dynamic_approved_pair_publication":bool(dynamic_live)}
    return {"phase":27,"scope":"SOURCE_ENGINE_PRODUCTION_READINESS","certified":all(checks.values()),"checks":checks,"eligible_unused_pairs":len(stock),"inventory_target":cfg["minimum_verified_inventory"],"dynamic_approved_pairs":len(approved),"candidate_outcomes":holds,"dynamic_live_post_count":len(dynamic_live),"publication_changes":False}
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    result=audit(lambda sql,params=None:remote(db,token,sql,params))
    print("PHASE27 CERTIFICATION "+canonical(result),flush=True)
    if not result["certified"]:sys.exit("PHASE27 CERTIFICATION HOLD: required evidence or inventory missing")
if __name__=="__main__":main()
