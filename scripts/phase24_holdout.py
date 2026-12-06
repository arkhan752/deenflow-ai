"""Separate held-out fixed-threshold validation. Not independent human certification.
Never tune thresholds from the holdout; never bypass daily inference admissions.
Completed batch scores persist so scheduled runs resume only unattempted batches.
"""
import datetime as dt,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("scripts","topics","editorial"):sys.path.insert(0,str(ROOT/folder))
from phase9_daily import canonical,sha,SmokeError
from phase9_live_budget import build
from phase9_inference import MODELS
from phase9_budget import LIMITS
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase16_semantic import validate_vectors
from supervised_semantic import classify
from topic_engine import cosine
STAGE="PHASE24_FIXED_HOLDOUT"
REVIEW=.658876
HARD=.82
# Interleave duplicates, distinct, related and exact without selecting by model score.
ORDER=[0,10,1,22,2,11,3,23,4,12,5,20,6,13,7,21,8,14,9,15,16,17,18,19]
def load():
    data=json.loads((ROOT/"data/topics/phase24_holdout.json").read_text())
    pairs=data["pairs"]
    old=json.loads((ROOT/"data/topics/phase18_semantic_benchmark.json").read_text())["pairs"]
    texts={p[k] for p in pairs for k in ("a","b")}
    if len(pairs)!=24 or len({p["id"] for p in pairs})!=24 or texts & {p[k] for p in old for k in ("a","b")} or any(not x.isascii() or not 1<=len(x.encode())<=1024 for x in texts):raise SmokeError("HOLDOUT_DATA")
    if any(p["label"] not in ("similar","distinct","related","exact") or (p["a"]==p["b"])!=(p["label"]=="exact") for p in pairs):raise SmokeError("HOLDOUT_LABEL")
    return data,[pairs[i] for i in ORDER]
def evaluate(pairs,vectors):
    if len(vectors)!=2*len(pairs):raise SmokeError("VECTOR_COUNT")
    return [{"id":p["id"],"label":p["label"],"score":round(cosine(vectors[2*i],vectors[2*i+1]),6),"decision":classify(round(cosine(vectors[2*i],vectors[2*i+1]),6),REVIEW,HARD,p["a"]==p["b"])} for i,p in enumerate(pairs)]
def summarize(rows):
    counts={k:sum(x["label"]==k for x in rows) for k in ("similar","distinct","related","exact")}
    misses=sum(x["label"] in ("similar","exact") and x["decision"]=="PASS" for x in rows)
    rejects=sum(x["label"]=="distinct" and x["decision"]=="REJECT" for x in rows)
    distinct_pass=sum(x["label"]=="distinct" and x["decision"]=="PASS" for x in rows)
    exact_reject=sum(x["label"]=="exact" and x["decision"]=="REJECT" for x in rows)
    complete=counts=={"similar":10,"distinct":10,"related":2,"exact":2} and len({r["id"] for r in rows})==24
    passed=complete and misses==0 and rejects==0 and distinct_pass>=3 and exact_reject==2
    return {"pairs_evaluated":len(rows),"counts":counts,"duplicate_misses":misses,"distinct_hard_rejects":rejects,"distinct_auto_pass":distinct_pass,"exact_rejects":exact_reject,"review_threshold":REVIEW,"hard_threshold":HARD,"holdout_result":("PASS" if passed else "HOLD") if complete else "INCOMPLETE","independent_dataset_review":False,"production_autonomous_calibrated":False,"publishable":False}
def main():
    data,pairs=load()
    digest=sha(canonical({"data":data,"review":REVIEW,"hard":HARD,"model":MODELS["embedding"],"order":ORDER}).encode())
    key="PHASE24-"+digest[:24]
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    date=dt.datetime.now(dt.timezone.utc).date().isoformat()
    admission=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? AND json_extract(detail,'$.role')='semantic_calibration'",[date])
    remaining=max(0,LIMITS["semantic_calibration"]-admission[0]["n"])
    invoke=build(query,date)
    results=[]
    for offset in range(0,len(pairs),4):
        batch=pairs[offset:offset+4];bid=key+"-"+str(offset//4)
        prior=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id",[bid,STAGE])
        if prior:
            if len(prior)!=2 or [x["outcome"] for x in prior]!=["STARTED","BATCH_PASS"]:raise SmokeError("PREVIOUS_BATCH_UNCERTAIN")
            report=json.loads(prior[1]["detail"])
            if report["digest"]!=digest or [x["id"] for x in report["rows"]]!=[x["id"] for x in batch]:raise SmokeError("BATCH_BINDING")
            results+=report["rows"];continue
        if remaining<=0:break
        lock=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[bid,STAGE,canonical({"digest":digest,"ids":[p["id"] for p in batch]}),bid,STAGE])
        if lock!=[{"run_id":bid}]:raise SmokeError("BATCH_LOCK")
        try:
            texts=[p[k] for p in batch for k in ("a","b")]
            vectors=validate_vectors(invoke("semantic_calibration",MODELS["semantic_calibration"],{"text":texts}),len(texts))
            rows=evaluate(batch,vectors)
            query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?)",[bid,STAGE,"BATCH_PASS",canonical({"digest":digest,"rows":rows})])
            results+=rows;remaining-=1
            print("PHASE24 BATCH_PASS "+str(offset//4),flush=True)
        except Exception as e:
            query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?)",[bid,STAGE,"HOLD",canonical({"digest":digest,"reason":type(e).__name__})])
            raise
    report={**summarize(results),"benchmark_sha256":digest,"model":MODELS["embedding"],"rows":results}
    outcome=report["holdout_result"]
    if outcome!="INCOMPLETE":
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,outcome,canonical(report),key,STAGE])
    print("PHASE24 REPORT "+canonical({k:v for k,v in report.items() if k!="rows"}),flush=True)
    if outcome=="HOLD":raise SmokeError("FIXED_HOLDOUT_FAILED")
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE24 HOLD "+type(e).__name__)
