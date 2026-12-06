"""Fixed-threshold fresh holdout; not an independent human dataset review.
No new production approval, no threshold relaxation, no publication.
"""
import datetime as dt,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
from phase9_daily import canonical,sha,SmokeError
from phase9_live_budget import build
from phase9_inference import MODELS
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase16_semantic import validate_vectors
from supervised_semantic import classify
from topic_engine import cosine
STAGE="PHASE24_AUTONOMOUS_HOLDOUT"
def dataset():
    data=json.loads((ROOT/"data/topics/phase24_autonomous_holdout.json").read_text())
    cfg=json.loads((ROOT/"config/topic_engine_config.json").read_text())["similarity"]["supervised_policy"]
    if data["model"]!=MODELS["embedding"] or data["review_threshold"]!=cfg["review_threshold"] or data["hard_threshold"]!=cfg["hard_reject"]:raise SmokeError("FROZEN_THRESHOLD_MISMATCH")
    pairs=data["pairs"];counts={k:sum(p["label"]==k for p in pairs) for k in ("similar","distinct","exact")}
    if len(pairs)!=24 or counts!={"similar":12,"distinct":8,"exact":4} or len({p["id"] for p in pairs})!=24:raise SmokeError("DATASET_COVERAGE")
    old=json.loads((ROOT/"data/topics/phase18_semantic_benchmark.json").read_text())["pairs"]
    prior={p[k] for p in old for k in ("a","b")}
    if any(p[k] in prior or not p[k].isascii() or not 1<=len(p[k].encode())<=1024 for p in pairs for k in ("a","b")) or any((p["a"]==p["b"])!=(p["label"]=="exact") for p in pairs):raise SmokeError("DATASET_LEAKAGE_OR_LABEL")
    return data
def evaluate(data,vectors):
    pairs=data["pairs"]
    if len(vectors)!=2*len(pairs):raise SmokeError("VECTOR_COUNT")
    rows=[]
    for i,p in enumerate(pairs):
        score=round(cosine(vectors[2*i],vectors[2*i+1]),6)
        rows.append({"id":p["id"],"label":p["label"],"score":score,"decision":classify(score,data["review_threshold"],data["hard_threshold"],p["a"]==p["b"])})
    misses=sum(r["label"] in ("similar","exact") and r["decision"]=="PASS" for r in rows)
    rejects=sum(r["label"]=="distinct" and r["decision"]=="REJECT" for r in rows)
    distinct=sum(r["label"]=="distinct" and r["decision"]=="PASS" for r in rows)
    exact=sum(r["label"]=="exact" and r["decision"]=="REJECT" for r in rows)
    a=data["acceptance"]
    ok=misses<=a["duplicate_misses"] and rejects<=a["distinct_hard_rejects"] and distinct>=a["min_distinct_pass"] and exact==a["exact_copy_rejects"]
    return {"technical_holdout":"PASS" if ok else "HOLD","duplicate_misses":misses,"distinct_hard_rejects":rejects,"distinct_auto_pass":distinct,"exact_copy_rejects":exact,"results":rows,"independent_dataset_review":False,"production_autonomous_calibrated":False}
def main():
    data=dataset();digest=sha(canonical(data).encode());key="PHASE24-"+digest[:24]
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token);query=lambda sql,params=None:remote(db,token,sql,params)
    prior=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id",[key,STAGE])
    if prior:
        if len(prior)==2 and prior[-1]["outcome"]=="TECHNICAL_PASS":print("PHASE24 SKIP_VERIFIED_PASS");return
        raise SmokeError("PREVIOUS_ATTEMPT_HOLD")
    if query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"dataset_sha256":digest}),key,STAGE])!=[{"run_id":key}]:raise SmokeError("LOCK")
    try:
        budget=build(query,dt.datetime.now(dt.timezone.utc).date().isoformat())
        texts=[p[k] for p in data["pairs"] for k in ("a","b")];vectors=[]
        for i in range(0,len(texts),8):
            batch=texts[i:i+8];vectors.extend(validate_vectors(budget("semantic_calibration",MODELS["semantic_calibration"],{"text":batch}),len(batch)))
        report=evaluate(data,vectors)
        report.update({"dataset_sha256":digest,"model":data["model"],"review_threshold":data["review_threshold"],"hard_threshold":data["hard_threshold"],"new_inference_calls":len(texts)//8,"publishable":False})
        outcome="TECHNICAL_PASS" if report["technical_holdout"]=="PASS" else "TECHNICAL_HOLD"
    except Exception as e:
        report={"dataset_sha256":digest,"reason":str(e)[:160] if isinstance(e,SmokeError) else type(e).__name__,"publishable":False};outcome="HOLD"
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?)",[key,STAGE,outcome,canonical(report)])
    print("PHASE24 "+outcome+" "+canonical({k:v for k,v in report.items() if k!="results"}),flush=True)
    if outcome!="TECHNICAL_PASS":sys.exit(1)
if __name__=="__main__":main()
