"""Phase 16: real candidate history comparison + bounded developer-authored screening.
No approval of production thresholds; no new images, source text or publication.
"""
import datetime as dt,json,math,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,target_date,SmokeError
from phase9_live_budget import build
from phase9_inference import MODELS
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase6_registry_plan import history
from topic_engine import cosine
import content_engine as ce
STAGE="PHASE16_SEMANTIC"
MODEL=MODELS["embedding"]
def full_prose(w,notes):
    w=ce.validate_writer(w)
    text=" ".join([w["title"],w["introduction"],w["understanding"],*w["actions"],w["caption"],w["cta"],notes["quran"],notes["hadith"]])
    if not text.isascii() or not 1<=len(text.encode())<=1024:raise SmokeError("SEMANTIC_TEXT_LIMIT")
    return text
def validate_vectors(result,n):
    data=result.get("data") if isinstance(result,dict) else None
    if not isinstance(data,list) or len(data)!=n:raise SmokeError("EMBEDDING_COUNT")
    for v in data:
        if not isinstance(v,list) or len(v)!=1024 or any(type(x) not in (int,float) or not math.isfinite(x) for x in v) or not any(v):raise SmokeError("EMBEDDING_SHAPE")
    return data
def evaluate(pairs,vectors):
    scores=[{"id":p["id"],"label":p["label"],"split":p["split"],"score":round(cosine(vectors[2*i],vectors[2*i+1]),6)} for i,p in enumerate(pairs)]
    positives=[r["score"] for r in scores if r["split"]=="train" and r["label"]=="similar"]
    if len(positives)<3:raise SmokeError("CALIBRATION_TRAIN")
    # Never relax prior provisional review threshold. A margin avoids tuning on held-out data.
    review=round(min(.675509,min(positives)-.05),6);hard=.82
    def classify(x):return "REJECT" if x>=hard else "HOLD" if x>=review else "PASS"
    test=[{**r,"decision":classify(r["score"])} for r in scores if r["split"]=="test"]
    misses=sum(r["label"]=="similar" and r["decision"]=="PASS" for r in test)
    distinct_holds=sum(r["label"]=="distinct" and r["decision"]!="PASS" for r in test)
    return {"review_threshold":review,"hard_threshold":hard,"scores":scores,"heldout":test,"similar_misses":misses,"distinct_holds_or_rejects":distinct_holds,"screening_status":"PASS" if misses==0 and distinct_holds==0 else "HOLD","production_calibrated":False}
def audit(query,date,budget):
    key="PHASE16-"+date
    drafts=query("SELECT detail FROM execution_logs WHERE stage='PHASE14_PRIVATE_GENERATION' AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=? LIMIT 2",[date])
    if len(drafts)!=1:raise SmokeError("NO_UNIQUE_CANDIDATE")
    d=json.loads(drafts[0]["detail"]);digest=sha(canonical(d).encode())
    review=query("SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' AND outcome='ENCRYPTED_REVIEW_READY' LIMIT 2",["PHASE15-"+date])
    if len(review)!=1 or json.loads(review[0]["detail"])["draft_sha256"]!=digest:raise SmokeError("REVIEW_HASH_MISMATCH")
    owner=query("SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE16_OWNER_REVIEW' AND outcome='OWNER_ATTESTED' LIMIT 2",["PHASE15-"+date])
    if len(owner)!=1 or json.loads(owner[0]["detail"])["draft_sha256"]!=digest:raise SmokeError("OWNER_REVIEW_MISSING")
    history_rows=history(query)
    if not history_rows or any(h["state"]!="PUBLISHED" for h in history_rows):raise SmokeError("HISTORY_NOT_STABLE")
    stored=query("SELECT p.post_id,m.embedding_model,m.semantic_text_sha256,m.embedding_json FROM posts p LEFT JOIN post_topic_metadata m ON m.post_id=p.post_id WHERE p.state='PUBLISHED' ORDER BY p.post_id")
    if {r["post_id"] for r in stored}!={r["post_id"] for r in history_rows} or len(stored)!=len(history_rows):raise SmokeError("HISTORY_INCOMPLETE")
    hist=[]
    for r in stored:
        if r["embedding_model"]!=MODEL:raise SmokeError("HISTORY_MODEL")
        v=validate_vectors({"data":[json.loads(r["embedding_json"])]},1)[0]
        hist.append((r["post_id"],v))
    prior=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
    prior_text=full_prose(prior["writer"],prior["visual_summaries"])
    first=next((r for r in stored if r["post_id"]=="FIRST-2026-12-05-IBADAT-06"),None)
    if first is None or first["semantic_text_sha256"]!=sha(prior_text.encode()):raise SmokeError("BASELINE_TEXT_MISMATCH")
    notes=json.loads((ROOT/"config/phase15_review.json").read_text())["visual_summaries"].get(d["topic_id"],{"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."})
    candidate=full_prose(d["writer"],notes)
    pairs=json.loads((ROOT/"data/topics/phase16_full_prose_screening.json").read_text())["pairs"]
    texts=[x[k] for x in pairs for k in ("a","b")]+[candidate,prior_text]
    if len(texts)!=16 or any(not x.isascii() or not 1<=len(x.encode())<=1024 for x in texts):raise SmokeError("SCREENING_DATA")
    if query("SELECT outcome FROM execution_logs WHERE run_id=? AND stage=? LIMIT 1",[key,STAGE]):print("PHASE16 SKIP_EXISTING");return
    lock=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"draft_sha256":digest}),key,STAGE])
    if lock!=[{"run_id":key}]:raise SmokeError("SEMANTIC_LOCK")
    try:
        vectors=[]
        for offset in (0,8):
            vectors.extend(validate_vectors(budget("embedding",MODEL,{"text":texts[offset:offset+8]}),8))
        calibration=evaluate(pairs,vectors[:14])
        baseline=cosine(vectors[-1],next(v for id,v in hist if id==first["post_id"]))
        if baseline<.995:raise SmokeError("BASELINE_EMBEDDING_DRIFT")
        comparisons=[{"post_id":id,"score":round(cosine(vectors[-2],v),6)} for id,v in hist]
        if history(query)!=history_rows:raise SmokeError("HISTORY_CHANGED")
        maximum=max(r["score"] for r in comparisons)
        decision="PASS" if maximum<calibration["review_threshold"] else "HOLD"
        m=d["source_metadata"]
        refs=query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[m["ayah_id"]])
        h=query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=? OR source_record_id=?",[m["canonical_candidate"],m["hadith_provider_id"]])
        report={"date":date,"draft_sha256":digest,"model":MODEL,"semantic_text_sha256":sha(candidate.encode()),"candidate_embedding":vectors[-2],"history_count":len(hist),"comparisons":comparisons,"max_similarity":maximum,"baseline_similarity":round(baseline,6),"current_candidate_screen":decision if not refs and not h else "HOLD_REFERENCE_REUSED","calibration":calibration,"dataset_scope":"DEVELOPER_AUTHORED_ORIGINAL_PROSE_ONLY_SEVEN_PAIRS","independent_dataset_review":False,"production_calibrated":False,"publishable":False}
        outcome="SCREENING_COMPLETE"
    except Exception as e:
        report={"date":date,"draft_sha256":digest,"reason":str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__,"publishable":False};outcome="HOLD"
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?)",[key,STAGE,outcome,canonical(report)])
    print("PHASE16 "+outcome,flush=True)
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    date=target_date(dt.datetime.now(dt.timezone.utc))
    audit(query,date,build(query,date))
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE16 HOLD "+(str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__))
