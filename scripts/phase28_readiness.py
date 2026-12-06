"""Quota-free benchmark QA, real stored-vector replay and certification readiness.
Never generates scores for the new benchmark or promotes production settings.
"""
import datetime as dt,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research","visual"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,SmokeError
from phase9_inference import MODELS
from phase6_registry_plan import history
from phase16_semantic import validate_vectors
from phase25_hybrid_diagnostic import historical_prose
from phase28_memory import recheck
from phase28_review import read,label_digest
from phase28_semantic import load,digest,history_audit,REPORT
from hybrid_semantic import decide
from topic_engine import cosine
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
def need(ok,reason):
    if not ok:raise SmokeError(reason)
def qa(data):
    pairs=data["pairs"];seen=set();texts={}
    norm=lambda s:" ".join(s.casefold().split())
    for p in pairs:
        a,b=map(norm,(p["a"],p["b"]))
        k=tuple(sorted((a,b)))
        need(k not in seen,"DUPLICATE_OR_REVERSED_PAIR")
        seen.add(k)
        for t in {a,b}:
            need(t not in texts,"REUSED_TEXT_ACROSS_PAIRS")
            texts[t]=p["id"]
    return {"pairs_checked":len(pairs),"unique_normalized_texts":len(texts),"pair_uniqueness":"PASS","semantic_labels_independently_verified":False}
def stored_replay(query):
    hist=history(query);byid={h["post_id"]:h for h in hist}
    # Only the latest three non-bootstrap live records; existing published/reserved
    # evidence is replayed, never represented as fresh held-out model accuracy.
    targets=sorted((h for h in hist if h["post_id"]!="FIRST-2026-12-05-IBADAT-06"),key=lambda r:r["publish_date"])[-3:]
    checked=0;comparisons=0;snapshots=0
    for h in targets:
        date=h["publish_date"]
        rows=query("SELECT detail FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC' AND outcome='SCREEN_PASS' AND json_extract(detail,'$.date')=? LIMIT 2",[date])
        need(len(rows)==1,"MISSING_LIVE_SCREEN")
        screen=json.loads(rows[0]["detail"]);need(screen["decision"]=="PASS" and screen["model"]==MODELS["embedding"],"LIVE_SCREEN_DECISION")
        prior=screen["history_ids"];need(len(set(prior))==len(prior) and all(x in byid and byid[x]["publish_date"]<date for x in prior),"LIVE_HISTORY_BINDING")
        # Bound audit cost. Larger histories continue using the main release gates.
        if len(prior)>200:continue
        v=validate_vectors({"data":[screen["embedding"]]},1)[0]
        current=query("SELECT embedding_model,embedding_json FROM post_topic_metadata WHERE post_id=?",[h["post_id"]])
        need(len(current)==1 and current[0]["embedding_model"]==MODELS["embedding"] and json.loads(current[0]["embedding_json"])==v,"LIVE_VECTOR_BINDING")
        text=historical_prose(query,h)
        need(sha(text.encode())==screen["semantic_text_sha256"],"LIVE_PROSE_BINDING")
        scores={x["post_id"]:x for x in screen["comparisons"]}
        need(len(scores)==len(prior)==len(screen["comparisons"]) and set(scores)==set(prior),"LIVE_COMPARISON_COVERAGE")
        for pid in prior:
            old=query("SELECT embedding_model,embedding_json FROM post_topic_metadata WHERE post_id=?",[pid])
            need(len(old)==1 and old[0]["embedding_model"]==MODELS["embedding"],"HISTORY_MODEL")
            ov=validate_vectors({"data":[json.loads(old[0]["embedding_json"])]},1)[0]
            score=round(cosine(v,ov),6)
            decision,overlap=decide(score,.658876,.82,text,historical_prose(query,byid[pid]))
            need(scores[pid]["score"]==score and scores[pid]["decision"]==decision=="PASS","LIVE_DECISION_REPLAY_MISMATCH")
            if "concept_overlap" in scores[pid]:need(scores[pid]["concept_overlap"]==overlap,"LIVE_CONCEPT_REPLAY_MISMATCH")
            comparisons+=1
        if "semantic_snapshot" in screen:
            drafts=query("SELECT detail FROM execution_logs WHERE stage='PHASE14_PRIVATE_GENERATION' AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=? LIMIT 2",[date])
            need(len(drafts)==1,"LIVE_DRAFT")
            # Historical snapshot integrity is checked by historical_prose. Current-policy
            # replay additionally confirms the fresh production contract for new records.
            need(recheck(query,json.loads(drafts[0]["detail"]),screen,[byid[x] for x in prior],v)=="PASS","LIVE_SNAPSHOT_RECHECK")
            snapshots+=1
        checked+=1
    return {"stored_live_screens_checked":checked,"stored_comparisons_replayed":comparisons,"new_snapshot_screens_checked":snapshots,"stored_replay":"PASS" if checked else "NO_LIVE_SCREEN","ai_calls":0}
def run(query):
    data,cfg,version,ds=load()
    result={**qa(data),**history_audit(query),**stored_replay(query),"dataset_sha256":ds,"labels_sha256":label_digest(data),"version_sha256":version,"reviewer_identity_independently_verified":False,"production_autonomous_calibrated":False,"publication_changes":False}
    from phase28_review_remediation import verify
    result["review_remediation"]=verify(data,cfg)
    result["independent_dataset_review"]=read(query,data,ds)
    batches=query("SELECT run_id,outcome,detail FROM execution_logs WHERE stage='PHASE28_SEMANTIC_BATCH' AND run_id LIKE ? ORDER BY log_id",["P28-"+version[:24]+"-%"])
    bykey={}
    for row in batches:bykey.setdefault(row["run_id"],[]).append(row)
    counts={"train":0,"holdout":0};holds=0
    for key,rows in bykey.items():
        if [r["outcome"] for r in rows]!=["STARTED","BATCH_PASS"]:holds+=1;continue
        d=json.loads(rows[1]["detail"]);need(d["version"]==version,"BATCH_VERSION")
        split="train" if "-train-" in key else "holdout"
        counts[split]+=len(d["scores"])
    result.update(training_evaluated=counts["train"],holdout_evaluated=counts["holdout"],uncertain_batches=holds)
    certificates=query("SELECT detail FROM execution_logs WHERE run_id=? AND stage=? AND outcome='SHADOW_CERTIFIED_OWNER_ATTESTED'",["P28-"+version[:24],REPORT])
    need(len(certificates)<=1,"CERTIFICATE_AMBIGUOUS")
    technical=False
    if certificates:
        d=json.loads(certificates[0]["detail"]);m=d["holdout"]
        technical=(d["dataset_sha256"]==ds and d["version_sha256"]==version and d["independent_dataset_review"] is True and m["counts"]==cfg["expected"]["holdout"] and m["duplicate_misses"]==0 and m["distinct_hard_rejects"]==0 and m["distinct_pass_rate"]>=.9 and m["exact_rejects"]==m["counts"]["exact"])
    checks={"dataset_structural_qa":True,"independent_label_review":result["independent_dataset_review"],"all_training_scores":counts["train"]==40,"all_holdout_scores":counts["holdout"]==60,"no_uncertain_batches":holds==0,"technical_acceptance":technical,"history_integrity":result["history_integrity"]=="PASS","new_live_snapshot_replay":result["new_snapshot_screens_checked"]>0}
    result.update(checks=checks,readiness="READY_FOR_CONTROLLED_PROMOTION_REVIEW" if all(checks.values()) else "HOLD")
    # This is an evidence report, not activation. No production flag is changed.
    return result
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    result=run(lambda sql,params=None:remote(db,token,sql,params))
    print("PHASE28 READINESS "+canonical(result),flush=True)
if __name__=="__main__":main()
