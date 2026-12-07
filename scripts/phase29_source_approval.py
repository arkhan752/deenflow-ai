"""Bounded shadow editorial approval. Never writes PHASE27_PAIR_APPROVAL.
Local lexical signals are triage, not a religious-context verdict.
Only original brief and boolean signals may reach AI; no source prose.
"""
import datetime as dt
import json
import re
import sys
import unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("scripts","research","topics","editorial"):
    sys.path.insert(0,str(ROOT/folder))
from phase9_daily import canonical,sha,SmokeError
from phase9_live_budget import build,snapshot
from phase9_inference import MODELS
from phase14_generation import model_json,quran,hadith
from phase27_approved import verified_candidate,digest
from phase27_database import queue
from phase27_verification import rights_ok,verify
from phase27_scholar_batch import page_confirm
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote

STAGE="PHASE29_EDITORIAL_SHADOW"
ATTEMPT="PHASE29_REVIEW_ATTEMPT"
CHECKS=("general_educational_scope","no_specific_ruling","no_promised_outcome","no_claim_of_source_verification")
def need(ok,reason):
    if not ok:raise SmokeError(reason)
def settings():
    c=json.loads((ROOT/"config/phase29_source_approval.json").read_text())
    need(c["version"]==1 and c["enabled"] is True and c["mode"]=="SHADOW_AUTOMATED_EDITORIAL_REVIEW" and c["production_admission"] is False and c["source_text_to_ai"] is False and c["paid_fallback"] is False and c["max_local_checks_per_run"]==5 and c["max_ai_pairs_per_utc_day"]==1 and c["min_remaining_neurons"]>=4000,"POLICY")
    for r in c["topics"].values():
        need(set(r)=={"terms","brief"} and isinstance(r["terms"],list) and 1<=len(r["terms"])<=8 and all(isinstance(t,str) and 1<=len(t)<=40 for t in r["terms"]) and r["brief"].isascii() and 10<=len(r["brief"])<=300,"TOPIC_POLICY")
    return c
def norm(text):
    return " ".join("".join(ch for ch in unicodedata.normalize("NFKC",text) if unicodedata.category(ch)!="Mn").split())
def has_term(text,terms):
    t=norm(text)
    return any(re.search(r"(?<!\w)"+re.escape(norm(k))+r"(?!\w)",t) is not None for k in terms)
def signals(q,h,rule):
    # Never return or persist matched words or actual source passages.
    return {"quran_topic_signal":has_term(q["urdu"],rule["terms"]),
            "hadith_topic_signal":has_term(h["urdu"],rule["terms"])}
def exclusions():
    rows=json.loads((ROOT/"config/phase27_scholar_report.json").read_text())["records"]
    return {(r["ayah_id"],r["hadith_provider_id"]) for r in rows if r["tier"]==3}
def scope(candidate,cfg):
    if (candidate["ayah_id"],candidate["hadith_provider_id"]) in exclusions():return "HOLD_PRIOR_REMAP"
    if candidate["topic_id"] not in cfg["topics"]:return "HOLD_OUTSIDE_SCOPE"
    return "CHECK"
def payload(brief,local,critic=False):
    instruction=("Independently critique" if critic else "Evaluate")+" the original generic Roman Urdu editorial brief only. The boolean lexical signals are NOT proof of source meaning or context. You have no source text; do not claim religious authority, authenticity, context, or source relationship. Reject specific religious rulings, promised outcomes, source claims, and anything beyond general educational scope. Output exact JSON with decision PASS or HOLD, checks containing four boolean keys: "+",".join(CHECKS)+". PASS only if all four true."
    return {"messages":[{"role":"system","content":instruction},{"role":"user","content":canonical({"original_brief":brief,"local_lexical_signals":local})}],"max_tokens":250,"stream":False,"reasoning_effort":"low"}
def verdict(raw):
    v=model_json(raw)
    need(isinstance(v,dict) and set(v)=={"decision","checks"} and v["decision"] in ("PASS","HOLD") and isinstance(v["checks"],dict) and set(v["checks"])==set(CHECKS) and all(type(x) is bool for x in v["checks"].values()),"REVIEW_SCHEMA")
    return v["decision"]=="PASS" and all(v["checks"].values())
def save(query,key,outcome,detail):
    d={**detail,"scope":"SHADOW_EDITORIAL_ONLY","production_eligible":False,"qualified_religious_review":False,"source_text_to_ai":False}
    encoded=canonical(d)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,outcome,encoded,key,STAGE])
    need(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE])==[{"outcome":outcome,"detail":encoded}],"RESULT_BINDING")
def budget_guard():
    need(snapshot()["remaining_neurons"]>=settings()["min_remaining_neurons"],"DAILY_PRODUCTION_HEADROOM")
def run(query,cfg,day,invoke,guard=budget_guard,qfetch=quran,hfetch=hadith):
    need(rights_ok(query),"SOURCE_RIGHTS_HOLD")
    done={r["run_id"] for r in query("SELECT DISTINCT run_id FROM execution_logs WHERE stage IN ('PHASE27_PAIR_APPROVAL','PHASE29_DIRECT_APPROVAL') AND outcome IN ('APPROVED','REVOKED')")}
    already=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage=? AND json_extract(detail,'$.day')=?",[ATTEMPT,day])[0]["n"]
    counts={"checked":0,"editorial_shadow_pass":0,"held":0,"ai_pairs":0,"production_admissions":0}
    # Preserve prior history. Try unexamined candidates first and never retry a consumed AI attempt on the same day.
    prior={r["candidate"]:r["last_day"] for r in query("SELECT json_extract(detail,'$.candidate_run_id') AS candidate,MAX(json_extract(detail,'$.day')) AS last_day FROM execution_logs WHERE stage=? GROUP BY candidate",[STAGE])}
    for row in sorted(queue(query),key=lambda r:(prior.get(r["run_id"],""),r["run_id"])):
        candidate_id=row["run_id"];c=row["detail"]["candidate"]
        if candidate_id in done or prior.get(candidate_id)==day:continue
        if counts["checked"]>=cfg["max_local_checks_per_run"]:break
        counts["checked"]+=1
        key="P29-"+sha(canonical([candidate_id,day,cfg]).encode())[:40]
        detail={"candidate_run_id":candidate_id,"day":day,"policy_sha256":digest(cfg)}
        try:
            status=scope(c,cfg)
            if status!="CHECK":raise SmokeError(status)
            bound,ev=verified_candidate(query,candidate_id)
            need(bound==c,"CANDIDATE_BINDING")
            detail["verification_sha256"]=digest(ev)
            need(not query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[c["ayah_id"]]) and not query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=? OR source_record_id=?",[ev["canonical_id"],c["hadith_provider_id"]]),"REFERENCE_USED")
            q=qfetch(*map(int,c["ayah_id"].split(":")));h=hfetch(c["hadith_provider_id"])
            need(verify(c,query,qfetch=lambda *_:q,hfetch=lambda *_:h)==ev.get("source_evidence",ev),"SOURCE_CHANGED")
            if ev["canonical_evidence_status"]=="EXTERNAL_COLLECTION_REVIEW_REQUIRED":
                page_confirm(c["hadith_provider_id"],ev["canonical_id"])
            local=signals(q,h,cfg["topics"][c["topic_id"]]);detail["local_signals"]=local
            need(all(local.values()),"HOLD_LOCAL_RELEVANCE")
            need(already+counts["ai_pairs"]<cfg["max_ai_pairs_per_utc_day"],"HOLD_DAILY_REVIEW_LIMIT")
            guard()
            claim="P29-UTC-"+day
            need(query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[claim,ATTEMPT,canonical({"day":day,"candidate_run_id":candidate_id}),claim,ATTEMPT])==[{"run_id":claim}],"HOLD_DAILY_REVIEW_LOCK")
            counts["ai_pairs"]+=1
            brief=cfg["topics"][c["topic_id"]]["brief"]
            writer=payload(brief,local);critic=payload(brief,local,True)
            detail["review_prompt_sha256"]=digest(writer);detail["critic_prompt_sha256"]=digest(critic)
            first=verdict(invoke("source_review",MODELS["source_review"],writer))
            detail["editorial_model_pass"]=first
            need(first,"HOLD_EDITORIAL_MODEL")
            guard()
            second=verdict(invoke("source_review_critic",MODELS["source_review_critic"],critic))
            detail["critic_model_pass"]=second
            need(second,"HOLD_CRITIC_MODEL")
            detail["original_brief"]=brief
            save(query,key,"EDITORIAL_SHADOW_PASS",detail);counts["editorial_shadow_pass"]+=1
        except Exception as e:
            safe=str(e) if isinstance(e,SmokeError) and str(e) in {"HOLD_PRIOR_REMAP","HOLD_OUTSIDE_SCOPE","CANDIDATE_BINDING","REFERENCE_USED","SOURCE_CHANGED","HOLD_LOCAL_RELEVANCE","HOLD_DAILY_REVIEW_LIMIT","HOLD_DAILY_REVIEW_LOCK","DAILY_PRODUCTION_HEADROOM","HOLD_EDITORIAL_MODEL","HOLD_CRITIC_MODEL","REVIEW_SCHEMA"} else type(e).__name__
            save(query,key,"HOLD",{**detail,"reason":safe});counts["held"]+=1
    print("PHASE29 "+canonical(counts),flush=True)
    return counts
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    day=dt.datetime.now(dt.timezone.utc).date().isoformat()
    run(query,settings(),day,build(query,day))
if __name__=="__main__":main()
