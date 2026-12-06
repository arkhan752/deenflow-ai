"""Evaluate frozen unseen examples at the already deployed thresholds.
Budgeted and resumable across UTC days. AI-authored labels are NOT independent human review.
No publishing changes, no new threshold fit, no retries of uncertain inference.
"""
import datetime as dt,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,SmokeError
from phase9_live_budget import build
from phase9_budget import LIMITS
from phase9_inference import MODELS
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase16_semantic import validate_vectors
from supervised_semantic import classify
from topic_engine import cosine
STAGE="PHASE24_SEMANTIC_HOLDOUT"
def summarize(rows):
    counts={k:sum(r["label"]==k for r in rows) for k in ("similar","distinct","related","exact")}
    misses=sum(r["label"] in ("similar","exact") and r["decision"]=="PASS" for r in rows)
    false_rejects=sum(r["label"]=="distinct" and r["decision"]=="REJECT" for r in rows)
    distinct_pass=sum(r["label"]=="distinct" and r["decision"]=="PASS" for r in rows)
    exact_rejects=sum(r["label"]=="exact" and r["decision"]=="REJECT" for r in rows)
    complete=len(rows)==24 and len({r["id"] for r in rows})==24 and counts["similar"]>=8 and counts["distinct"]>=8 and counts["exact"]>=2
    passed=complete and misses==0 and false_rejects==0 and exact_rejects==counts["exact"] and distinct_pass/counts["distinct"]>=.25
    return {"evaluated":len(rows),"counts":counts,"duplicate_misses":misses,"distinct_hard_rejects":false_rejects,"distinct_auto_pass":distinct_pass,"exact_copy_rejects":exact_rejects,"result":("PASS" if passed else "HOLD") if complete else "INCOMPLETE","independent_human_review":False,"production_autonomous_calibrated":False}
def dataset():
    d=json.loads((ROOT/"data/topics/phase24_semantic_holdout.json").read_text())
    old=json.loads((ROOT/"data/topics/phase18_semantic_benchmark.json").read_text())
    known={p[k] for p in old["pairs"] for k in ("a","b")}
    pairs=d["pairs"]
    if len(pairs)!=24 or len({p["id"] for p in pairs})!=24 or (d["review_threshold"],d["hard_threshold"])!=(.658876,.82) or any(p["label"] not in ("similar","distinct","related","exact") or (p["a"]==p["b"])!=(p["label"]=="exact") or any(not p[k].isascii() or not 1<=len(p[k].encode())<=1024 or p[k] in known for k in ("a","b")) for p in pairs):raise SmokeError("HOLDOUT_DATA")
    return d
def evaluate(pairs,vectors,review,hard):
    return [{"id":p["id"],"label":p["label"],"score":round(cosine(vectors[2*i],vectors[2*i+1]),6),"decision":classify(round(cosine(vectors[2*i],vectors[2*i+1]),6),review,hard,p["a"]==p["b"])} for i,p in enumerate(pairs)]
def run(query,invoke,day,d):
    digest=sha(canonical(d).encode());key="PHASE24-"+digest[:24]
    results=[]
    for i in range(0,24,4):
        batch=d["pairs"][i:i+4];bid=key+"-"+str(i//4)
        previous=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id",[bid,STAGE])
        if previous:
            if len(previous)!=2 or [x["outcome"] for x in previous]!=["STARTED","BATCH_COMPLETE"]:raise SmokeError("PREVIOUS_BATCH_UNCERTAIN")
            rows=json.loads(previous[1]["detail"])["rows"]
            if [x["id"] for x in rows]!=[x["id"] for x in batch]:raise SmokeError("BATCH_ID_MISMATCH")
            results.extend(rows);continue
        n=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.role')='semantic_calibration' AND json_extract(detail,'$.post_date')=?",[day])[0]["n"]
        if n>=LIMITS["semantic_calibration"]:break
        claim=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[bid,STAGE,canonical({"dataset_sha256":digest}),bid,STAGE])
        if claim!=[{"run_id":bid}]:raise SmokeError("BATCH_LOCK")
        texts=[p[k] for p in batch for k in ("a","b")]
        vectors=validate_vectors(invoke("semantic_calibration",MODELS["semantic_calibration"],{"text":texts}),len(texts))
        rows=evaluate(batch,vectors,d["review_threshold"],d["hard_threshold"])
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'BATCH_COMPLETE',?)",[bid,STAGE,canonical({"dataset_sha256":digest,"rows":rows})])
        results.extend(rows)
    report={**summarize(results),"dataset_sha256":digest,"model":MODELS["semantic_calibration"],"review_threshold":d["review_threshold"],"hard_threshold":d["hard_threshold"]}
    print("PHASE24 HOLDOUT "+canonical(report),flush=True)
    if report["result"]!="INCOMPLETE":
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,"HOLDOUT_"+report["result"],canonical(report),key,STAGE])
    return report
def main():
    d=dataset()
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    day=dt.datetime.now(dt.timezone.utc).date().isoformat()
    run(query,build(query,day),day,d)
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE24 HOLD "+type(e).__name__)
