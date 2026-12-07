"""Bounded automatic resolution of explicit canonical labels; never creates approvals."""
import json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","topics","editorial","scripts"):
    sys.path.insert(0,str(ROOT/folder))
from phase27_database import queue
from phase27_approved import digest
from phase27_verification import verify,rights_ok
from phase27_scholar_batch import page_refs
from phase9_daily import canonical,sha,SmokeError
from source_common import http
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
STAGE="PHASE27_PROVIDER_PAGE_EVIDENCE"
def single_label(refs,ev):
    if len(refs)!=1 or ev.get("canonical_evidence_status") not in ("HOLD_MISSING_REFERENCE","EXPLICIT_SINGLE_REFERENCE"):return None
    label=next(iter(refs))
    if not re.fullmatch(r"(?:bukhari|muslim):[1-9][0-9]{0,5}",label) or ev.get("canonical_id") not in (None,label):return None
    return label
def record_label(query,key,row,ev,url,label):
    p={"candidate_sha256":digest(row["detail"]),"source_evidence":ev,"canonical_id":label,"url":url,"method":"EXACT_SINGLE_PROVIDER_PAGE_LABEL","label_sha256":sha(label.encode())}
    detail=canonical(p)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'VERIFIED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,detail,key,STAGE])
    if query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE])!=[{"outcome":"VERIFIED","detail":detail}]:raise SmokeError("PROVIDER_EVIDENCE_READBACK")

def run(query,verify_fn=verify,fetch=http):
    if not rights_ok(query):raise SmokeError("SOURCE_RIGHTS_HOLD")
    done={r["run_id"] for r in query("SELECT DISTINCT run_id FROM execution_logs WHERE (stage IN ('PHASE27_PAIR_APPROVAL','PHASE29_DIRECT_APPROVAL') AND outcome IN ('APPROVED','REVOKED')) OR (stage=? AND outcome='VERIFIED')",[STAGE])}
    counts={"verified":0,"held":0,"attempted":0}
    last={r["run_id"]:r["last_day"] for r in query("SELECT run_id,MAX(json_extract(detail,'$.day')) AS last_day FROM execution_logs WHERE stage='PHASE27_PROVIDER_PAGE_ATTEMPT' GROUP BY run_id")}
    for row in sorted(queue(query),key=lambda r:(last.get(r["run_id"],""),r["run_id"])):
        key=row["run_id"]
        if key in done or row["outcome"] not in ("HOLD_CANONICAL_REFERENCE","HOLD_SOURCE_VERIFICATION"):continue
        if counts["attempted"]>=5:break
        # At most one page attempt per candidate per calendar day; rotate oldest untried first.
        prior=query("SELECT run_id FROM execution_logs WHERE run_id=? AND stage='PHASE27_PROVIDER_PAGE_ATTEMPT' AND json_extract(detail,'$.day')=date('now')",[key])
        if prior:continue
        counts["attempted"]+=1
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE27_PROVIDER_PAGE_ATTEMPT','STARTED',json_object('day',date('now')))",[key])
        c=row["detail"]["candidate"]
        try:
            hid=c["hadith_provider_id"]
            if not re.fullmatch(r"[1-9][0-9]{0,8}",hid):raise SmokeError("PROVIDER_ID")
            ev=verify_fn(c,query)
            url="https://hadeethenc.com/en/browse/hadith/"+hid
            label=single_label(page_refs(fetch(url,headers={"Accept":"text/html"},attempts=2)),ev)
            if not label:raise SmokeError("NO_UNAMBIGUOUS_LABEL")
            record_label(query,key,row,ev,url,label)
            counts["verified"]+=1
        except Exception:counts["held"]+=1
    print("PHASE27 PROVIDER_EVIDENCE "+canonical(counts),flush=True)
    return counts
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params))
if __name__=="__main__":main()
