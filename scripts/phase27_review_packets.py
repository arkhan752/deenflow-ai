"""Create review-ready evidence packets without granting or implying approval.
Only IDs, hashes, public source links, and review requirements are exported.
"""
import json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","topics","editorial","scripts"):
    sys.path.insert(0,str(ROOT/folder))
from phase27_database import queue
from phase27_approved import verified_candidate, digest, STAGE
from phase27_verification import rights_ok
from phase3_cloudflare import secret, SmokeError
from phase6_seed_d1 import find_db, remote

def packets(query, candidate_fn=verified_candidate):
    if not rights_ok(query):
        raise SmokeError("SOURCE_RIGHTS_HOLD")
    resolved={r["run_id"] for r in query("SELECT DISTINCT run_id FROM execution_logs WHERE stage IN (?, 'PHASE29_DIRECT_APPROVAL') AND outcome IN ('APPROVED','REVOKED')",[STAGE])}
    ready=[]; held=[]
    for row in queue(query):
        key=row["run_id"]
        if key in resolved: continue
        try:
            c,ev=candidate_fn(query,key)
        except SmokeError:
            held.append({"candidate_run_id":key,"status":"SOURCE_OR_CANONICAL_EVIDENCE_HOLD"})
            continue
        links=["https://quran.com/"+c["ayah_id"].replace(":","/"),
               "https://hadeethenc.com/ar/browse/hadith/"+c["hadith_provider_id"]]
        if ev.get("canonical_evidence_status")=="EXTERNAL_COLLECTION_REVIEW_REQUIRED":
            links.append(ev["collection_url"])
        ready.append({"candidate_run_id":key,"verification_sha256":digest(ev),
                      "topic_id":c["topic_id"],"ayah_id":c["ayah_id"],
                      "hadith_provider_id":c["hadith_provider_id"],"canonical_id":ev["canonical_id"],
                      "evidence_links":links,"status":"AWAITING_QUALIFIED_REVIEW",
                      "required_review_fields":["decision","reviewer_id","reviewed_at","relationship_kind","reviewed_brief"],
                      "publishable":False,"independent_review":False})
    return {"version":1,"purpose":"EVIDENCE_ONLY_NOT_APPROVAL","review_ready":ready,"held":held,
            "production_approval_changes":False}

def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    result=packets(lambda sql,params=None:remote(db,token,sql,params))
    path=Path(os.environ["RUNNER_TEMP"])/"phase27-review-queue.json"
    path.write_text(json.dumps(result,indent=2,ensure_ascii=True)+"\n")
    print("PHASE27 REVIEW_QUEUE "+json.dumps({"review_ready":len(result["review_ready"]),"held":len(result["held"]),"production_approval_changes":False}),flush=True)
if __name__=="__main__":main()
