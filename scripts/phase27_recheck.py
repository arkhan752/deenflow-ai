"""Bounded retry of held records; append evidence, never override candidate or approve."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","topics","editorial","scripts"):sys.path.insert(0,str(ROOT/folder))
from phase27_database import queue
from phase27_verification import verify
from phase27_relevance import triage
from phase27_source_discovery import settings
from phase9_daily import canonical,sha
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
STAGE="PHASE27_RECHECK_V2"
def run(query,cfg,verify_fn=verify):
    results={}
    for row in queue(query):
        if row["outcome"] not in ("HOLD_CANONICAL_REFERENCE","HOLD_SOURCE_VERIFICATION"):continue
        key=row["run_id"]
        if query("SELECT outcome FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE]):continue
        if sum(results.values())>=5:break
        candidate=row["detail"]["candidate"]
        try:
            ev=verify_fn(candidate,query);status=triage(candidate,ev,cfg)
            reason=ev["canonical_evidence_status"]
        except Exception as e:
            ev={};status="HOLD_SOURCE_VERIFICATION"
            # Safe diagnostic classification, never print source text or raw responses.
            msg=str(e).casefold()
            reason="GRADE_NOT_APPROVED" if "grade" in msg or "sahih" in msg else "PINNED_EDITION_OR_RECORD_MISMATCH" if "export" in msg or "version" in msg or "record mismatch" in msg else "SOURCE_FETCH_OR_VALIDATION_FAILURE"
        data={"candidate":candidate,"candidate_sha256":sha(canonical(row["detail"]).encode()),"evidence":ev,"reason":reason,"publishable":False}
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,status,canonical(data),key,STAGE])
        results[reason]=results.get(reason,0)+1
    print("PHASE27 RECHECK "+canonical(results),flush=True)
    return results
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params),settings())
if __name__=="__main__":main()
