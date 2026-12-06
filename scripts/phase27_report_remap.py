"""Apply the exact remap recommended in the owner-supplied scholarly report.
Preserve the original held candidate. No blanket approval or source-check bypass."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","research","topics","editorial"):sys.path.insert(0,str(ROOT/f))
from phase27_approved import need,digest,verified_candidate,available_pairs
from phase27_database import key,queue
from phase27_verification import verify,rights_ok
from phase27_scholar_batch import page_confirm,STAGE
from phase27_review_intake import admit
from phase14_generation import settings
from phase9_daily import canonical
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
def config():
    cfg=json.loads((ROOT/"config/phase27_report_remap.json").read_text())
    orig=json.loads((ROOT/"config/phase27_scholar_report.json").read_text())
    lead=cfg["record"]
    old=[x for x in orig["records"] if x["lead_id"]==cfg["original_lead_id"]]
    need(cfg["scope"]=="OWNER_REPORT_RECOMMENDED_REMAP" and cfg["reviewer_identity_independently_verified"] is False and len(old)==1 and old[0]["tier"]==3 and old[0]["verdict"]=="HOLD_REMAP","REMAP_REPORT_SCOPE")
    need((lead["topic_id"],lead["ayah_id"],lead["hadith_provider_id"],lead["canonical_lead"])==("iman-09","2:286","58144","bukhari:5269") and old[0]["ayah_id"]==cfg["original_ayah_id"]=="33:5" and old[0]["hadith_provider_id"]==lead["hadith_provider_id"],"EXACT_REMAP_ONLY")
    return cfg
def run(query,verify_fn=verify,page_fn=page_confirm):
    cfg=config();lead=cfg["record"]
    need(rights_ok(query),"RIGHTS_HOLD")
    rows=queue(query);original=[x for x in rows if x["run_id"]==cfg["original_candidate_run_id"]]
    need(len(original)==1 and original[0]["outcome"]=="HOLD_CANONICAL_REFERENCE","ORIGINAL_HOLD_REQUIRED")
    old=original[0]["detail"]["candidate"]
    need(old["ayah_id"]=="33:5" and old["hadith_provider_id"]=="58144" and old["topic_id"]=="iman-09","ORIGINAL_CANDIDATE_MISMATCH")
    need(not query("SELECT run_id FROM execution_logs WHERE run_id=? AND stage='PHASE27_PAIR_APPROVAL' AND outcome='APPROVED'",[cfg["original_candidate_run_id"]]),"ORIGINAL_NOT_HELD")
    c={**old,"ayah_id":lead["ayah_id"],"discovery_method":"SCHOLAR_REPORT_RECOMMENDED_REMAP","remap_of":cfg["original_candidate_run_id"],"research_lead":{"canonical_id":lead["canonical_lead"],"provider_url":lead["provider_url"],"quran_url":lead["quran_url"],"brief":lead["reviewed_brief"]}}
    k=key(c)
    need(not any(x["run_id"]!=k and x["detail"]["candidate"]["ayah_id"]==lead["ayah_id"] for x in rows),"AYAH_ALREADY_CANDIDATE")
    need(not query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[lead["ayah_id"]]) and not query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=? OR source_record_id=?",[lead["canonical_lead"],lead["hadith_provider_id"]]),"REFERENCE_USED")
    ev=verify_fn(c,query);need(ev.get("canonical_id") in (None,lead["canonical_lead"]),"CANONICAL_CONFLICT")
    page=page_fn(lead["hadith_provider_id"],lead["canonical_lead"])
    record={"candidate":c,"evidence":ev,"publishable":False,"independent_review":False}
    detail=canonical(record)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,'PHASE27_SOURCE_CANDIDATE','HOLD_QUALIFIED_RELIGIOUS_REVIEW',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE27_SOURCE_CANDIDATE') AND NOT EXISTS(SELECT 1 FROM execution_logs WHERE stage='PHASE27_SOURCE_CANDIDATE' AND run_id<>? AND (json_extract(detail,'$.candidate.ayah_id')=? OR json_extract(detail,'$.candidate.hadith_provider_id')=?))",[k,detail,k,cfg["original_candidate_run_id"],lead["ayah_id"],lead["hadith_provider_id"]])
    need(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='PHASE27_SOURCE_CANDIDATE'",[k])==[{"outcome":"HOLD_QUALIFIED_RELIGIOUS_REVIEW","detail":detail}],"REMAP_READBACK")
    packet=canonical({"candidate_sha256":digest(record),"report_record_sha256":digest(lead),"source_evidence":ev,"page":page,"reviewer_identity_independently_verified":False})
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'VERIFIED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[k,STAGE,packet,k,STAGE])
    need(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[k,STAGE])==[{"outcome":"VERIFIED","detail":packet}],"REMAP_EVIDENCE_READBACK")
    _,bound=verified_candidate(query,k)
    review={"candidate_run_id":k,"verification_sha256":digest(bound),"decision":"APPROVED","reviewer_id":"owner-supplied-report-20261206","reviewed_at":"2026-12-06T00:00:00Z","canonical_id":lead["canonical_lead"],"relationship_kind":"THEMATIC","reviewed_brief":lead["reviewed_brief"],"evidence_links":[lead["quran_url"],"https://hadeethenc.com/ar/browse/hadith/"+lead["hadith_provider_id"],page["url"]]}
    admit(query,review,verify_fn=lambda *_:ev)
    n=len(available_pairs(query,settings()["candidate_seeds"]))
    print("PHASE27 REMAP_ADMITTED "+canonical({"eligible_unused_pairs":n,"original_held":True,"new_ayah":lead["ayah_id"],"canonical":lead["canonical_lead"],"identity_independently_verified":False}),flush=True)
    return n
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params))
if __name__=="__main__":main()
