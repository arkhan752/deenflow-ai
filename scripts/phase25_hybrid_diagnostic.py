"""Read-only diagnostic replay of stored scores, not a new independent holdout.
Also check the exact original prose for the existing live publication history.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("scripts","topics","editorial","research","visual"):sys.path.insert(0,str(ROOT/folder))
from phase9_daily import canonical,sha,SmokeError
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
from phase16_semantic import full_prose
from hybrid_semantic import decide
from phase6_registry_plan import history
def historical_prose(query,row):
    p=row["post_id"]
    if p=="FIRST-2026-12-05-IBADAT-06":
        d=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
        text=full_prose(d["writer"],d["visual_summaries"])
    else:
        records=query("SELECT detail FROM execution_logs WHERE stage='PHASE14_PRIVATE_GENERATION' AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=? LIMIT 2",[row["publish_date"]])
        if len(records)!=1:raise SmokeError("HISTORY_PROSE_MISSING")
        d=json.loads(records[0]["detail"])
        if d["topic_id"]!=row["topic_id"]:raise SmokeError("HISTORY_TOPIC_MISMATCH")
        notes=json.loads((ROOT/"config/phase15_review.json").read_text())["visual_summaries"].get(d["topic_id"],{"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."})
        if d.get("source_pair_origin"):notes={"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."}
        screens=query("SELECT detail FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC' AND outcome='SCREEN_PASS' AND json_extract(detail,'$.date')=? LIMIT 2",[row["publish_date"]])
        if len(screens)>1:raise SmokeError("HISTORY_SCREEN_AMBIGUOUS")
        screen=json.loads(screens[0]["detail"]) if screens else {}
        if "semantic_snapshot" in screen:
            from phase28_memory import bound_text
            text=bound_text(d,screen)
        else:text=full_prose(d["writer"],notes)
    if query("SELECT semantic_text_sha256 FROM post_topic_metadata WHERE post_id=?",[p])!=[{"semantic_text_sha256":sha(text.encode())}]:raise SmokeError("HISTORY_PROSE_HASH_MISMATCH")
    return text
def replay(query,path,stage,outcome,digest_field,rows_field):
    d=json.loads((ROOT/path).read_text())
    old=query("SELECT detail FROM execution_logs WHERE stage=? AND outcome=?",[stage,outcome])
    if len(old)!=1:raise SmokeError("REPLAY_EVIDENCE")
    report=json.loads(old[0]["detail"])
    if digest_field=="dataset_sha256" and report[digest_field]!=sha(canonical(d).encode()):raise SmokeError("DATASET_MISMATCH")
    lookup={p["id"]:p for p in d["pairs"]}
    rows=[]
    for x in report[rows_field]:
        p=lookup[x["id"]]
        if x["label"]!=p["label"]:raise SmokeError("LABEL_MISMATCH")
        decision,overlap=decide(x["score"],.658876,.82,p["a"],p["b"])
        rows.append({**x,"hybrid":decision,"overlap":overlap})
    misses=sum(x["label"] in ("similar","exact") and x["hybrid"]=="PASS" for x in rows)
    print("HYBRID DIAGNOSTIC "+canonical({"evaluated":len(rows),"duplicate_misses":misses,"distinct_pass":sum(x["label"]=="distinct" and x["hybrid"]=="PASS" for x in rows),"distinct_reject":sum(x["label"]=="distinct" and x["hybrid"]=="REJECT" for x in rows),"exact_reject":sum(x["label"]=="exact" and x["hybrid"]=="REJECT" for x in rows),"scope":"KNOWN_DATA_DIAGNOSTIC_ONLY","production_autonomous_calibrated":False}),flush=True)
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    replay(query,"data/topics/phase24_autonomous_holdout.json","PHASE24_AUTONOMOUS_HOLDOUT","TECHNICAL_HOLD","dataset_sha256","results")
    hist=history(query)
    for row in hist:historical_prose(query,row)
    print("HYBRID HISTORY_HASH_PASS "+str(len(hist)),flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("HYBRID HOLD "+(str(e) if isinstance(e,SmokeError) else type(e).__name__))
