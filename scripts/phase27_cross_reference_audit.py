"""Read-only source cross-reference lead audit, then append digest-bound review packets.
Public collection research is not a qualified religious decision. No production alias writes.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research"):sys.path.insert(0,str(ROOT/f))
from phase27_database import queue
from phase27_verification import verify
from phase27_approved import digest
from phase9_daily import canonical,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from source_common import read_json
from hadith_source import BASE
STAGE="PHASE27_CROSS_REFERENCE_REVIEW"
def run(query,verify_fn=verify):
    cfg=json.loads((ROOT/"config/phase27_cross_reference_leads.json").read_text())
    records=cfg["records"]
    count=0
    for row in queue(query):
        c=row["detail"]["candidate"];lead=records.get(c["hadith_provider_id"])
        if not lead:continue
        ev=verify_fn(c,query)
        if ev["source_metadata"]["hadith_urdu_sha256"]!=lead["hadith_urdu_sha256"] or ev["attribution_sha256"]!=lead["attribution_sha256"]:raise SmokeError("CROSS_REFERENCE_SOURCE_CHANGED")
        if ev.get("canonical_id") not in (None,lead["canonical_id"]):raise SmokeError("CROSS_REFERENCE_CONFLICT")
        data={"candidate":c,"candidate_sha256":digest(row["detail"]),"verification_sha256":digest(ev),"source_evidence":ev,"canonical_lead":lead["canonical_id"],"collection_url":lead["collection_url"],"provider_url":"https://hadeethenc.com/en/browse/hadith/"+c["hadith_provider_id"],"quran_url":"https://quran.com/"+c["ayah_id"].replace(":","/"),"match_basis":lead["match_basis"],"publishable":False,"independent_review":False}
        detail=canonical(data);key=row["run_id"]
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'HOLD_QUALIFIED_REVIEW',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,detail,key,STAGE])
        if query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE])!=[{"outcome":"HOLD_QUALIFIED_REVIEW","detail":detail}]:raise SmokeError("CROSS_REFERENCE_PACKET_READBACK")
        count+=1
    print("PHASE27 CROSS_REFERENCE_PACKETS "+str(count),flush=True)
    return count
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params))
    # Publisher catalog metadata only: diagnose mappings without exposing hadith prose.
    catalog,_=read_json(BASE+"/categories/list/?language=en")
    ids={"1","3","4","5","133","134","136","137","140","146"}
    print("PHASE27 CATEGORY_METADATA "+canonical([{"id":str(r.get("id")),"title":r.get("title"),"count":r.get("hadeeths_count")} for r in catalog if str(r.get("id")) in ids]),flush=True)
if __name__=="__main__":main()
