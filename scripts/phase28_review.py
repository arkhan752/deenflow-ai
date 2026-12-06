"""Explicit owner-supplied independent label review intake.
No invented reviewer identity, no production promotion, no source publication.
"""
import json,re,sys,datetime as dt
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase9_daily import canonical,sha,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
STAGE="PHASE28_LABEL_REVIEW"
def need(ok,reason):
    if not ok:raise SmokeError(reason)
def label_digest(data):
    return sha(canonical([{"id":r["id"],"label":r["label"]} for r in data["pairs"]]).encode())
def validate(report,data,ds):
    need(isinstance(report,dict) and set(report)=={"dataset_sha256","labels_sha256","reviewer_id","review_date","independent_review_attested","decision","approved_ids"},"REVIEW_SCHEMA")
    need(report["dataset_sha256"]==ds and report["labels_sha256"]==label_digest(data),"REVIEW_DIGEST")
    need(report["independent_review_attested"] is True and report["decision"]=="APPROVE_ALL_LABELS","REVIEW_DECISION")
    need(isinstance(report["reviewer_id"],str) and re.fullmatch(r"[A-Za-z0-9_.-]{2,100}",report["reviewer_id"]) is not None,"REVIEWER_ID")
    try:date=dt.date.fromisoformat(report["review_date"])
    except (ValueError,TypeError):raise SmokeError("REVIEW_DATE")
    need(date<=dt.datetime.now(dt.timezone.utc).date(),"REVIEW_DATE")
    ids=report["approved_ids"]
    need(isinstance(ids,list) and len(ids)==len(data["pairs"]) and set(ids)=={p["id"] for p in data["pairs"]},"REVIEW_COVERAGE")
    return {"review":report,"reviewer_identity_independently_verified":False}
def read(query,data,ds):
    key="P28-REVIEW-"+ds[:32]
    rows=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id",[key,STAGE])
    if not rows:return False
    need(len(rows)==1 and rows[0]["outcome"]=="OWNER_ATTESTED","REVIEW_RECORD")
    record=json.loads(rows[0]["detail"])
    need(record==validate(record["review"],data,ds),"REVIEW_RECORD_BINDING")
    return True
def admit(query,report,data,ds):
    record=validate(report,data,ds);key="P28-REVIEW-"+ds[:32];detail=canonical(record)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'OWNER_ATTESTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,detail,key,STAGE])
    need(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE])==[{"outcome":"OWNER_ATTESTED","detail":detail}],"REVIEW_READBACK")
    return True
def main():
    from phase28_semantic import load
    need(len(sys.argv)==2,"SUPPLY_PRIVATE_REVIEW_JSON")
    path=Path(sys.argv[1]);need(path.is_file() and 0<path.stat().st_size<=32768,"REVIEW_FILE")
    data,_,_,ds=load()
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    admit(lambda sql,params=None:remote(db,token,sql,params),json.loads(path.read_text()),data,ds)
    print("PHASE28 OWNER_ATTESTED_LABEL_REVIEW_ADMITTED")
if __name__=="__main__":main()
