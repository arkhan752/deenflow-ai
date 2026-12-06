"""Resumable shadow calibration, frozen independent holdout, live history integrity audit.
No production threshold change, no publication, no fabricated reviewer attestation.
"""
import datetime as dt,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research","visual"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,SmokeError
from phase9_live_budget import build
from phase9_budget import LIMITS
from phase9_inference import MODELS
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase6_registry_plan import history
from phase16_semantic import validate_vectors
from phase25_hybrid_diagnostic import historical_prose
from hybrid_semantic import decide
from topic_engine import cosine
STAGE="PHASE28_SEMANTIC_BATCH"
LOCK="PHASE28_FROZEN_CALIBRATION"
REPORT="PHASE28_CERTIFICATION"
LABELS=("similar","exact","related","distinct")
def require(ok,reason):
    if not ok:raise SmokeError(reason)
def digest(v):return sha(canonical(v).encode())
def load():
    data=json.loads((ROOT/"data/topics/phase28_benchmark.json").read_text())
    cfg=json.loads((ROOT/"config/phase28_semantic_policy.json").read_text())
    require(cfg["scope"]=="SHADOW_ONLY_NO_PRODUCTION_THRESHOLD_CHANGE" and cfg["model"]==MODELS["embedding"] and cfg["independent_review_required"] is True and data["version"]==cfg["version"]==2 and data["label_review"]=="CONDITIONAL_CORRECTIONS_APPLIED_FINAL_SIGNOFF_PENDING","POLICY")
    p=data["pairs"];require(len(p)==100 and len({x["id"] for x in p})==100,"DATASET_SIZE")
    for x in p:
        require(set(x)=={"id","split","label","a","b"} and x["split"] in ("train","holdout") and x["label"] in LABELS,"DATASET_SCHEMA")
        require(all(isinstance(x[k],str) and x[k].isascii() and 1<=len(x[k].encode())<=1024 for k in ("a","b")),"DATASET_TEXT")
        require((" ".join(x["a"].casefold().split())==" ".join(x["b"].casefold().split()))==(x["label"]=="exact"),"EXACT_LABEL")
    for split,expected in cfg["expected"].items():
        require({label:sum(x["split"]==split and x["label"]==label for x in p) for label in LABELS}==expected,"LABEL_COVERAGE")
    norm=lambda text:" ".join(text.casefold().split())
    train={norm(x[k]) for x in p if x["split"]=="train" for k in ("a","b")}
    hold={norm(x[k]) for x in p if x["split"]=="holdout" for k in ("a","b")}
    require(not train&hold,"SPLIT_TEXT_LEAKAGE")
    for path in sorted((ROOT/"data/topics").glob("phase*.json")):
        if path.name=="phase28_benchmark.json":continue
        old=json.loads(path.read_text())
        if not isinstance(old,dict):continue
        known={norm(x[k]) for x in old.get("pairs",[]) if isinstance(x,dict) for k in ("a","b") if isinstance(x.get(k),str)}
        require(not hold&known,"OLDER_DATASET_TEXT_LEAKAGE")
    from phase28_review_remediation import verify
    verify(data,cfg)
    impl={name:sha((ROOT/name).read_bytes()) for name in ("topics/hybrid_semantic.py","topics/supervised_semantic.py","topics/topic_engine.py","scripts/phase28_semantic.py","scripts/phase28_review.py","scripts/phase28_review_remediation.py")}
    return data,cfg,digest({"dataset":data,"policy":cfg,"implementation":impl}),digest(data)
def metrics(rows,pairs,review,hard):
    byid={p["id"]:p for p in pairs}
    require(len(rows)==len(pairs) and {r["id"] for r in rows}==set(byid),"SCORE_COVERAGE")
    out=[]
    for row in rows:
        p=byid[row["id"]]
        score=row["score"]
        require(type(score) in (float,int) and math.isfinite(score) and -1<=score<=1,"SCORE_RANGE")
        decision,overlap=decide(score,review,hard,p["a"],p["b"])
        out.append({"id":p["id"],"label":p["label"],"score":score,"decision":decision,"overlap":overlap})
    count=lambda label,decision:sum(r["label"]==label and r["decision"]==decision for r in out)
    totals={l:sum(p["label"]==l for p in pairs) for l in LABELS}
    return {"rows":out,"counts":totals,"duplicate_misses":count("similar","PASS")+count("exact","PASS"),"distinct_hard_rejects":count("distinct","REJECT"),"distinct_pass":count("distinct","PASS"),"distinct_pass_rate":round(count("distinct","PASS")/max(1,totals["distinct"]),6),"exact_rejects":count("exact","REJECT"),"related_holds":count("related","HOLD"),"related_rejects":count("related","REJECT")}
def train(rows,pairs,cfg):
    require(all(p["split"]=="train" for p in pairs),"TRAIN_ONLY")
    options=[]
    for threshold in cfg["threshold_grid"]:
        require(threshold<=cfg["max_review"]<cfg["hard_reject"],"THRESHOLD_GRID")
        m=metrics(rows,pairs,threshold,cfg["hard_reject"])
        if m["duplicate_misses"]==0 and m["distinct_hard_rejects"]==0 and m["exact_rejects"]==m["counts"]["exact"]:options.append((m["distinct_pass"],threshold))
    if not options:return {"status":"HOLD_NO_SAFE_TRAIN_THRESHOLD"}
    _,threshold=max(options)
    return {"status":"FROZEN","review_threshold":threshold,"hard_threshold":cfg["hard_reject"],"train_scores_sha256":digest(rows),"train_metrics":{k:v for k,v in metrics(rows,pairs,threshold,cfg["hard_reject"]).items() if k!="rows"}}
def history_audit(query):
    hist=history(query);require(len(hist)<=10000,"HISTORY_LIMIT")
    for h in hist:
        text=historical_prose(query,h)
        rows=query("SELECT embedding_model,embedding_json,semantic_text_sha256 FROM post_topic_metadata WHERE post_id=?",[h["post_id"]])
        require(len(rows)==1 and rows[0]["embedding_model"]==MODELS["embedding"] and rows[0]["semantic_text_sha256"]==sha(text.encode()),"HISTORY_BINDING")
        validate_vectors({"data":[json.loads(rows[0]["embedding_json"])]},1)
    return {"history_records":len(hist),"history_integrity":"PASS"}
def append_once(query,key,stage,outcome,detail):
    encoded=canonical(detail)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=? AND outcome=?)",[key,stage,outcome,encoded,key,stage,outcome])
    require(query("SELECT detail FROM execution_logs WHERE run_id=? AND stage=? AND outcome=?",[key,stage,outcome])==[{"detail":encoded}],"EVIDENCE_READBACK")
def batches(query,pairs,split,version,remaining,invoke,limit):
    rows=[];calls=0
    for offset in range(0,len(pairs),4):
        batch=pairs[offset:offset+4];ids=[x["id"] for x in batch]
        key="P28-"+version[:24]+"-"+split+"-"+str(offset//4)
        prev=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id",[key,STAGE])
        if prev:
            require([p["outcome"] for p in prev]==["STARTED","BATCH_PASS"],"UNCERTAIN_BATCH_NO_RETRY")
            result=json.loads(prev[1]["detail"])
            require(result["version"]==version and result["ids"]==ids and [r["id"] for r in result["scores"]]==ids,"BATCH_BINDING")
            rows+=result["scores"];continue
        if remaining<=0 or calls>=limit:break
        if query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"version":version,"ids":ids}),key,STAGE])!=[{"run_id":key}]:raise SmokeError("BATCH_LOCK")
        try:
            texts=[p[k] for p in batch for k in ("a","b")]
            vs=validate_vectors(invoke("semantic_calibration",MODELS["semantic_calibration"],{"text":texts}),len(texts))
            scores=[{"id":p["id"],"score":round(cosine(vs[2*i],vs[2*i+1]),6)} for i,p in enumerate(batch)]
            append_once(query,key,STAGE,"BATCH_PASS",{"version":version,"ids":ids,"scores":scores})
            rows+=scores;calls+=1;remaining-=1
        except Exception as e:
            append_once(query,key,STAGE,"HOLD",{"version":version,"reason":type(e).__name__})
            raise
    return rows,calls
def run(query,invoke,date):
    data,cfg,version,dataset_sha=load()
    key="P28-"+version[:24]
    hist=history_audit(query)
    admission=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? AND json_extract(detail,'$.role')='semantic_calibration'",[date])
    remaining=max(0,LIMITS["semantic_calibration"]-admission[0]["n"])
    tr=[p for p in data["pairs"] if p["split"]=="train"];ho=[p for p in data["pairs"] if p["split"]=="holdout"]
    rows,calls=batches(query,tr,"train",version,remaining,invoke,cfg["max_calls_per_run"])
    from phase28_review import read as read_review,label_digest
    reviewed=read_review(query,data,dataset_sha)
    report={"labels_sha256":label_digest(data),"dataset_sha256":dataset_sha,"version_sha256":version,"model":cfg["model"],"training_evaluated":len(rows),"training_total":len(tr),"holdout_evaluated":0,"holdout_total":len(ho),"remaining_daily_calls_before_run":remaining,"new_calls":calls,"independent_dataset_review":reviewed,"reviewer_identity_independently_verified":False,"production_autonomous_calibrated":False,"publication_changes":False,**hist}
    if len(rows)!=len(tr):
        report["status"]="INCOMPLETE_TRAINING";return report
    frozen=train(rows,tr,cfg)
    append_once(query,key,LOCK,frozen["status"],frozen)
    report["frozen_calibration"]=frozen
    if frozen["status"]!="FROZEN":
        report["status"]=frozen["status"];return report
    # Independent labels must be reviewed before any holdout model scores are produced.
    if not reviewed:
        report["status"]="HOLD_INDEPENDENT_LABEL_REVIEW";return report
    hrows,n=batches(query,ho,"holdout",version,remaining-calls,invoke,cfg["max_calls_per_run"]-calls)
    report.update(holdout_evaluated=len(hrows),new_calls=calls+n)
    if len(hrows)!=len(ho):
        report["status"]="INCOMPLETE_HOLDOUT";return report
    m=metrics(hrows,ho,frozen["review_threshold"],frozen["hard_threshold"])
    a=cfg["acceptance"]
    technical=m["duplicate_misses"]==a["duplicate_misses"] and m["distinct_hard_rejects"]==a["distinct_hard_rejects"] and m["distinct_pass_rate"]>=a["min_distinct_pass_rate"] and m["exact_rejects"]==m["counts"]["exact"]
    # Independent label review must bind to this exact dataset; no fabricated attestation.
    report.update(status=("SHADOW_CERTIFIED_OWNER_ATTESTED" if reviewed else "TECHNICAL_PASS_REVIEW_PENDING") if technical else "TECHNICAL_HOLD",holdout_metrics={k:v for k,v in m.items() if k!="rows"})
    append_once(query,key,REPORT,report["status"],{"dataset_sha256":dataset_sha,"version_sha256":version,"frozen":frozen,"holdout":m,"independent_dataset_review":reviewed,"reviewer_identity_independently_verified":False,"production_autonomous_calibrated":False})
    return report
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    date=dt.datetime.now(dt.timezone.utc).date().isoformat()
    print("PHASE28 REPORT "+canonical(run(query,build(query,date),date)),flush=True)
if __name__=="__main__":main()
