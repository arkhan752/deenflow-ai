"""Daily supervised semantic screening using a pinned real-model benchmark.
No publish/approval writes; no regeneration; unknown history or evidence HOLD."""
import datetime as dt,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research","visual"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,target_date,SmokeError
from phase9_live_budget import build
from phase9_inference import MODELS
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase6_registry_plan import history
from phase16_semantic import full_prose,validate_vectors
from supervised_semantic import classify
from topic_engine import cosine
STAGE="PHASE18_DAILY_SEMANTIC"
def verify_benchmark(report,cfg):
    if report.get("supervised_benchmark")!="PASS" or report.get("benchmark_sha256")!=cfg["benchmark_sha256"] or report.get("model")!=MODELS["embedding"] or report.get("review_threshold")!=cfg["review_threshold"] or report.get("hard_threshold")!=cfg["hard_reject"] or report.get("duplicate_misses")!=0 or report.get("distinct_hard_rejects")!=0 or report.get("production_autonomous_calibrated") is not False:raise SmokeError("BENCHMARK_EVIDENCE")
def compare(vector,rows,expected,review,hard):
    if len(rows)!=len(expected) or {r["post_id"] for r in rows}!={r["post_id"] for r in expected}:raise SmokeError("INCOMPLETE_HISTORY")
    results=[]
    for r in rows:
        if r["embedding_model"]!=MODELS["embedding"]:raise SmokeError("HISTORY_MODEL")
        h=validate_vectors({"data":[json.loads(r["embedding_json"])]},1)[0]
        score=round(cosine(vector,h),6)
        results.append({"post_id":r["post_id"],"score":score,"decision":classify(score,review,hard)})
    return results
def one(query,sql,params,label):
    rows=query(sql,params)
    if len(rows)!=1:raise SmokeError("MISSING_OR_AMBIGUOUS_"+label)
    return json.loads(rows[0]["detail"])
def run(query,date,budget):
    cfg=json.loads((ROOT/"config/topic_engine_config.json").read_text())["similarity"]["supervised_policy"]
    if cfg["daily_screening_enabled"] is not True:raise SmokeError("SCREENING_DISABLED")
    benchmark=one(query,"SELECT detail FROM execution_logs WHERE stage='PHASE18_SEMANTIC_CALIBRATION' AND outcome='BENCHMARK_PASS' AND json_extract(detail,'$.benchmark_sha256')=?",[cfg["benchmark_sha256"]],"BENCHMARK")
    verify_benchmark(benchmark,cfg)
    from daily_backup import candidate_rows,review_key
    draft_rows=candidate_rows(query,date)
    if not draft_rows:
        raise SmokeError("NO_COMPLETED_WRITER_DRAFT")
    if len(draft_rows)!=1:raise SmokeError("AMBIGUOUS_WRITER_DRAFT")
    draft=json.loads(draft_rows[0]["detail"])
    digest=sha(canonical(draft).encode())
    notes=json.loads((ROOT/"config/phase15_review.json").read_text())["visual_summaries"].get(draft["topic_id"],{"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."})
    if draft.get("source_pair_origin"):notes={"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."}
    prose=full_prose(draft["writer"],notes);ph=sha(prose.encode())
    from phase28_memory import daily_thresholds, notes_snapshot
    review,hard=daily_thresholds(cfg)
    key="PHASE18-DAILY-"+date+"-"+digest[:16]+("" if review==cfg["review_threshold"] else "-r"+str(review).replace(".",""))
    try:
        critic=one(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_CRITIC' AND outcome='PROSE_PASS'",[review_key(date,draft)],"CRITIC")
        render=one(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' AND outcome='ENCRYPTED_REVIEW_READY'",[review_key(date,draft)],"RENDER")
        if critic["draft_sha256"]!=digest or render["draft_sha256"]!=digest:raise SmokeError("DRAFT_HASH")
    except SmokeError as e:
        # Durable SCREEN_HOLD for this exact draft: Phase15 backup recovery keys
        # off it, and reruns stay idempotent instead of dying before any audit row.
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'SCREEN_HOLD',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,canonical({"date":date,"draft_sha256":digest,"reason":str(e),"publishable":False}),key,STAGE])
        raise
    # Scheduled reruns must not treat this exact already-screened reservation as
    # uncertain history or repeat inference. Never convert a prior HOLD to PASS.
    existing=query("SELECT outcome FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id",[key,STAGE])
    if existing:
        if existing==[{"outcome":"STARTED"},{"outcome":"SCREEN_PASS"}]:
            print("PHASE18 DAILY SKIP_EXISTING_SCREEN_PASS");return
        raise SmokeError("SCREENING_PREVIOUS_HOLD_OR_INCOMPLETE")
    hist=history(query)
    if any(h["state"]!="PUBLISHED" for h in hist):raise SmokeError("HISTORY_UNCERTAIN")
    if len(hist)>10000:raise SmokeError("HISTORY_LIMIT")
    history_ids=[h["post_id"] for h in hist]
    if query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"draft_sha256":digest,"history_ids":history_ids}),key,STAGE])!=[{"run_id":key}]:raise SmokeError("SCREENING_LOCK")
    try:
        old=query("SELECT detail FROM execution_logs WHERE stage='PHASE16_SEMANTIC' AND outcome='SCREENING_COMPLETE' AND run_id=? AND json_extract(detail,'$.draft_sha256')=?",["PHASE16-"+date,digest])
        cached=json.loads(old[0]["detail"]) if len(old)==1 else {}
        prior_hold=query("SELECT detail FROM execution_logs WHERE stage=? AND outcome='SCREEN_HOLD' AND json_extract(detail,'$.date')=? AND json_extract(detail,'$.draft_sha256')=? ORDER BY log_id DESC LIMIT 1",[STAGE,date,digest])
        prior_sem=json.loads(prior_hold[0]["detail"]) if len(prior_hold)==1 else {}
        if draft.get("replaces_sha256"):
            backup=draft["backup_vector"]
            if backup["model"]!=MODELS["embedding"] or backup["text_sha256"]!=ph:raise SmokeError("BACKUP_VECTOR_BINDING")
            vector=validate_vectors({"data":[backup["embedding"]]},1)[0];origin="VERIFIED_BACKUP_EMBEDDING"
        elif cached.get("model")==MODELS["embedding"] and cached.get("semantic_text_sha256")==ph:
            vector=validate_vectors({"data":[cached["candidate_embedding"]]},1)[0];origin="EXISTING_VERIFIED_EMBEDDING"
        elif prior_sem.get("model")==MODELS["embedding"] and prior_sem.get("semantic_text_sha256")==ph and isinstance(prior_sem.get("embedding"),list):
            vector=validate_vectors({"data":[prior_sem["embedding"]]},1)[0];origin="EXISTING_VERIFIED_EMBEDDING"
        else:
            vector=validate_vectors(budget("embedding",MODELS["embedding"],{"text":[prose]}),1)[0];origin="BUDGETED_NEW_EMBEDDING"
        scores=[]
        for h in hist:
            rows=query("SELECT post_id,embedding_model,embedding_json FROM post_topic_metadata WHERE post_id=?",[h["post_id"]])
            comparison=compare(vector,rows,[h],review,hard)[0]
            # Additional conservative concept check; never downgrade HOLD/REJECT.
            from phase25_hybrid_diagnostic import historical_prose
            from hybrid_semantic import decide
            previous_text=historical_prose(query,h)
            decision,overlap=decide(comparison["score"],review,hard,prose,previous_text)
            comparison.update(decision=decision,concept_overlap=overlap,hybrid_policy="CONSERVATIVE_CONCEPT_V1")
            scores.append(comparison)
        if history(query)!=hist:raise SmokeError("HISTORY_CHANGED")
        m=draft["source_metadata"]
        if not m.get("canonical_candidate"):decision="HOLD_ALIAS_UNVERIFIED"
        elif query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[m["ayah_id"]]) or query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=? OR source_record_id=?",[m["canonical_candidate"],m["hadith_provider_id"]]):decision="REJECT_REFERENCE_REUSED"
        else:decision="REJECT" if any(s["decision"]=="REJECT" for s in scores) else "HOLD" if any(s["decision"]=="HOLD" for s in scores) else "PASS"
        report={"date":date,"draft_sha256":digest,"semantic_text_sha256":ph,"model":MODELS["embedding"],"embedding":vector,"embedding_origin":origin,"history_ids":history_ids,"comparisons":scores,"benchmark_sha256":cfg["benchmark_sha256"],"review_threshold":review,"hard_threshold":hard,"decision":decision,"scope":"SUPERVISED_ORIGINAL_PROSE_SCREEN_ONLY","production_autonomous_calibrated":False,"publishable":False}
        report["semantic_snapshot"]=notes_snapshot(draft,notes)
        outcome="SCREEN_"+decision
    except Exception as e:
        report={"date":date,"draft_sha256":digest,"reason":type(e).__name__,"publishable":False};outcome="HOLD"
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?)",[key,STAGE,outcome,canonical(report)])
    print("PHASE18 DAILY "+outcome,flush=True)
def schedule_ready(query,date):
    from daily_backup import candidate_rows,review_key
    rows=candidate_rows(query,date)
    if len(rows)!=1:return False
    draft=json.loads(rows[0]["detail"])
    key=review_key(date,draft)
    return (bool(query("SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE15_CRITIC' AND outcome='PROSE_PASS' LIMIT 1",[key]))
            and bool(query("SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' AND outcome='ENCRYPTED_REVIEW_READY' LIMIT 1",[key])))
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    from phase9_daily import preparation_date
    now=dt.datetime.now(dt.timezone.utc)
    date=preparation_date(query,now,target_date(now))
    if os.environ.get("GITHUB_EVENT_NAME") in ("schedule","push","workflow_run") and not schedule_ready(query,date):
        print("PHASE18 DAILY SKIP_AWAITING_PHASE15");return
    run(query,date,build(query,date))
def entry():
    # A controlled SmokeError is a fail-closed business HOLD (missing evidence,
    # semantic hold, already screened), not an infrastructure failure: exit 0
    # so GitHub does not mail "run failed" for an expected outcome, and the
    # downstream Phase22 plan can run and skip cleanly. Unexpected exceptions
    # (DB/auth/network/programming errors) still fail the run.
    try:main()
    except SmokeError as e:
        print("::warning::PHASE18 DAILY HOLD "+str(e),flush=True);return 0
    except Exception as e:
        print("PHASE18 DAILY ERROR "+type(e).__name__,flush=True);return 1
    return 0
if __name__=="__main__":
    sys.exit(entry())
