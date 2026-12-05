"""One bounded benchmark on newly authored disjoint training and test prose.
Separate durable calibration budget role, same global cap; no content/image regeneration."""
import datetime as dt,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,SmokeError
from phase9_live_budget import build
from phase9_inference import MODELS
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase16_semantic import validate_vectors
from supervised_semantic import assess,classify
STAGE="PHASE18_SEMANTIC_CALIBRATION"
def main():
    p=json.loads((ROOT/"config/phase18_semantic_policy.json").read_text())
    data=json.loads((ROOT/"data/topics/phase18_semantic_benchmark.json").read_text())
    pairs=data["pairs"]
    texts=[r[k] for r in pairs for k in ("a","b")]
    if len(pairs)!=24 or len({r["id"] for r in pairs})!=24 or any(not t.isascii() or not 1<=len(t.encode())<=1024 for t in texts):raise SmokeError("BENCHMARK_DATA")
    train={t for r in pairs if r["split"]=="train" for t in (r["a"],r["b"])}
    test={t for r in pairs if r["split"]=="test" for t in (r["a"],r["b"])}
    if train&test:raise SmokeError("TRAIN_TEST_LEAKAGE")
    digest=sha(canonical({"policy":p,"data":data}).encode())
    key="PHASE18-"+digest[:24]
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    if query("SELECT outcome FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE]):print("PHASE18 SKIP_EXISTING");return
    if query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"benchmark_sha256":digest}),key,STAGE])!=[{"run_id":key}]:raise SmokeError("CALIBRATION_LOCK")
    try:
        # Calibration uses its actual execution day, not another post's allowance.
        invoke=build(query,dt.datetime.now(dt.timezone.utc).date().isoformat())
        vectors=[]
        for i in range(0,len(texts),8):
            batch=texts[i:i+8]
            vectors.extend(validate_vectors(invoke("semantic_calibration",MODELS["semantic_calibration"],{"text":batch}),len(batch)))
        report=assess(pairs,vectors,p)
        prior=query("SELECT detail FROM execution_logs WHERE stage='PHASE16_SEMANTIC' AND outcome='SCREENING_COMPLETE' AND run_id='PHASE16-2026-12-06'")
        if len(prior)!=1:raise SmokeError("PREVIOUS_CANDIDATE_EVIDENCE")
        candidate=json.loads(prior[0]["detail"])
        report.update({"benchmark_sha256":digest,"model":p["model"],"sample_pairs":len(pairs),"new_inference_calls":len(texts)//8,"previous_candidate_score":candidate["max_similarity"],"previous_candidate_decision":classify(candidate["max_similarity"],report["review_threshold"],report["hard_threshold"]),"publishable":False})
        outcome="BENCHMARK_PASS" if report["supervised_benchmark"]=="PASS" else "BENCHMARK_HOLD"
    except Exception as e:
        report={"benchmark_sha256":digest,"reason":str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__,"publishable":False}
        outcome="HOLD"
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?)",[key,STAGE,outcome,canonical(report)])
    print("PHASE18 "+outcome,flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE18 HOLD "+type(e).__name__)
