"""Phase 14: unattended private candidate generation. No production approval or publishing.
Only original planning labels/brief and original prose enter AI; source records stay in RAM.
The D1 execution log stores IDs, hashes and original candidate copy, not source text.
"""
import datetime as dt, json, os, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","editorial","topics"):
    sys.path.insert(0,str(ROOT/folder))
from phase9_daily import config,worker_check,plan,target_date,canonical,sha,SmokeError
from phase9_live_budget import build
from phase9_inference import MODELS
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret,text_response
from verbatim_source import quran,hadith
import content_engine as ce
from caption_format import format_reader_caption, verified_collection_reference
STAGE="PHASE14_PRIVATE_GENERATION"
def settings():
    c=json.loads((ROOT/"config/phase14_generation.json").read_text())
    if c.get("enabled") is not True or c.get("scope")!="PRIVATE_REVIEW_ONLY" or c.get("publishable") is not False or c.get("paid_fallback") is not False:
        raise SmokeError("PRIVATE_GENERATION_DISABLED")
    return c
def model_json(response):
    raw=text_response(response)
    if raw is None and isinstance(response,dict) and isinstance(response.get("response"),dict):raw=response["response"]
    return ce.extract_single_json(raw)
def check_reader_copy(writer):
    for text in (writer["title"],writer["introduction"],writer["understanding"],
                 writer["caption"],writer["cta"],*writer["actions"],*writer["alt_text"]):
        if re.search(r"\b(?:is brief ke mutabiq|raza+mandi\W+(?:ya+ni|matlab)\W+(?:faiz|sood|riba))\b",text,re.I):
            raise ce.EditorialError("Invalid draft terminology or internal brief language")

def proposal(raw,seed=None):
    obj=ce.strict_json(raw)
    if set(obj)!={"ayah_id","hadith_provider_id","writer"}:raise SmokeError("PROPOSAL_SCHEMA")
    a,h=obj["ayah_id"],obj["hadith_provider_id"]
    if not isinstance(a,str) or not re.fullmatch(r"[1-9][0-9]{0,2}:[1-9][0-9]{0,2}",a) or not isinstance(h,str) or not re.fullmatch(r"[1-9][0-9]{0,8}",h):
        raise SmokeError("PROPOSAL_ID")
    if seed and (a!=seed["ayah_id"] or h!=seed["hadith_provider_id"]):raise SmokeError("SEED_REFERENCE_CHANGED")
    w=ce.validate_writer(obj["writer"])
    check_reader_copy(w)
    # Scripture and source identifiers are inserted by the deterministic formatter.
    for field in ("title","introduction","understanding","caption","cta",*()):
        if re.search(r"\b(?:hadith|hadees|ayat|surah|bukhari|muslim)\s*[0-9]|\d+\s*:\s*\d+",w[field],re.I):raise SmokeError("AI_REFERENCE_IN_PROSE")
    return a,h,w
def metadata(q,h,a,hid,seed=None):
    if q.get("id")!=a or h.get("id")!=hid or h.get("grade")!="صحيح":raise SmokeError("SOURCE_ID_OR_GRADE")
    for rec,fields in ((q,("arabic","urdu")),(h,("urdu",))):
        for f in fields:
            if not isinstance(rec.get(f),str) or sha(rec[f].encode())!=rec.get(f+"_sha256"):raise SmokeError("SOURCE_HASH")
        if not rec.get("source_notice") or not rec.get("version"):raise SmokeError("SOURCE_METADATA")
    if seed and seed.get("status")=="REVIEWED_DYNAMIC":
        from phase27_verification import canonical_candidates
        matches=canonical_candidates(h["attribution"])
        if seed.get("reference_method")=="REVIEWED_EXTERNAL_COLLECTION":
            if matches not in (set(),{seed["canonical_id"]}) or sha(h["attribution"].encode())!=seed["attribution_sha256"] or h["urdu_sha256"]!=seed["verified_source_metadata"]["hadith_urdu_sha256"]:raise SmokeError("SOURCE_CANONICAL_REFERENCE_MISMATCH")
        elif matches!={seed["canonical_id"]}:raise SmokeError("SOURCE_CANONICAL_REFERENCE_MISMATCH")
    elif seed:
        combined=h["reference"]+" "+h["attribution"]
        if seed["collection_arabic"] not in combined or not re.search(r"(?<!\d)"+re.escape(seed["collection_number"])+r"(?!\d)",combined):
            raise SmokeError("SOURCE_CANONICAL_REFERENCE_MISMATCH")
    return {"ayah_id":a,"hadith_provider_id":hid,"quran_arabic_sha256":q["arabic_sha256"],"quran_urdu_sha256":q["urdu_sha256"],"hadith_urdu_sha256":h["urdu_sha256"],"quran_notice_sha256":sha(q["source_notice"].encode()),"hadith_notice_sha256":sha(h["source_notice"].encode()),"quran_version":q["version"],"hadith_version":h["version"],"grade":"SAHIH_SOURCE_METADATA","canonical_candidate":seed["canonical_id"] if seed else None}
def writer_payload(topic,seed):
    style=(ROOT/"editorial/prompts/writer.md").read_text()
    style=style.replace("Return exactly one JSON object with keys:", "The nested writer object has keys:")
    instruction="Respond ONLY with one raw JSON object; no markdown fences or extra text. You are drafting original Roman Urdu educational copy for private review only. The following writer rules apply to the nested writer object. Keep understanding under 200 characters. Never mention the brief or instructions. Do not output quotations, scripture, translations, legal rulings or grading. Use only the original topic/brief; no claims about exact evidence. Return one JSON object with exactly ayah_id (string), hadith_provider_id (string) and writer (nested DRAFT object). If fixed IDs supplied, copy them exactly. Otherwise suggest ONE Quran surah:ayah and ONE HadeethEnc numeric record ID as unverified leads only. Never imply a source was verified. Never write Surah:Ayah digits like 12:34 or Hadith/verse numbers in any prose field. If uncertain output {\\\"status\\\":\\\"REJECT\\\"}.\n"+style
    data={"topic_id":topic["topic_id"],"title":topic["title"],"research_objective":topic["research_objective"],"fixed_candidate":{k:seed[k] for k in ("ayah_id","hadith_provider_id","brief")} if seed else None}
    if seed and seed.get("scholar_guardrails"):
        data["fixed_candidate"]["scholar_guardrails"]=seed["scholar_guardrails"]
        data["title"]="Reviewed theme from brief"
        data["research_objective"]=seed["brief"]
        instruction+=" Follow all scholar guardrails and the reviewed brief; if original topic framing conflicts, follow the reviewed brief. Do not infer new rulings."
    if seed and seed.get("automated_evidence_guardrails"):
        data["fixed_candidate"]["automated_evidence_guardrails"]=seed["automated_evidence_guardrails"]
        data["title"]="Read the original evidence"
        data["research_objective"]=seed["brief"]
        instruction+=" Follow the automated evidence guardrails exactly. Do not infer religious meaning or use the topic label to expand the brief."
    return {"messages":[{"role":"system","content":instruction},{"role":"user","content":canonical(data)}],"max_tokens":1200,"stream":False,"reasoning_effort":"low"}
def critique(budget,topic,seed,w):
    # A prose-only check, deliberately not a religious/source verification verdict.
    prompt="Assess ONLY the original Roman Urdu draft against the topic and optional unapproved editorial brief. Reject invented quotations, unsupported religious claims, fatwas, overly specific promises, robotic language or unrelated actions. Return exactly JSON {\\\"decision\\\":\\\"PASS\\\" or \\\"REJECT\\\"}. This is not source authentication or publication approval."
    obj=model_json(budget("critic",MODELS["critic"],{"messages":[{"role":"system","content":prompt},{"role":"user","content":canonical({"topic":topic["title"],"brief":seed["brief"] if seed else None,"writer":w})}],"max_tokens":200,"stream":False}))
    if set(obj)!={"decision"} or obj["decision"] not in ("PASS","REJECT"):raise SmokeError("PROSE_CRITIC_SCHEMA")
    return obj["decision"]
def report(query,key,outcome,data):
    data={**data,"publishable":False,"scope":"PRIVATE_REVIEW_ONLY"}
    row=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?) RETURNING run_id",[key,STAGE,outcome,canonical(data)])
    if row!=[{"run_id":key}]:raise SmokeError("PRIVATE_AUDIT_WRITE")
    # Only stage and IDs, never text or secrets, appear in public Actions logs.
    print("PHASE14 "+outcome,flush=True)
WRITER_RECOVERABLE_ERRORS={"AI_ANALYTICS_INCOMPLETE","AI_USAGE_UNKNOWN","AI_ANALYTICS_SCHEMA_REJECTED","PROPOSAL_SCHEMA","PROPOSAL_ID","AI_REFERENCE_IN_PROSE","SEED_REFERENCE_CHANGED","EditorialError","SmokeError"}
SAFE_SMOKE_ERRORS={"AI_ANALYTICS_INCOMPLETE","AI_FREE_PLAN_NOT_CONFIRMED","AI_USAGE_UNKNOWN","AI_ANALYTICS_PERMISSION_REQUIRED","AI_ANALYTICS_SCHEMA_REJECTED","PROPOSAL_SCHEMA","PROPOSAL_ID","AI_REFERENCE_IN_PROSE","SEED_REFERENCE_CHANGED","DYNAMIC_SOURCE_CHANGED","CANONICAL_CONFLICT","SOURCE_CANONICAL_REFERENCE_MISMATCH","SOURCE_ID_OR_GRADE","SOURCE_HASH","SOURCE_METADATA","REFERENCE_REUSED","CANONICAL_REUSED"}
def safe_error(error):
    msg=str(error)
    if isinstance(error,ce.EditorialError):
        return msg[:160] if msg and all(32<=ord(c)<127 for c in msg) else "EditorialError"
    return msg if isinstance(error,SmokeError) and msg in SAFE_SMOKE_ERRORS else type(error).__name__
def dynamic_writer_for_seed(topic_id,seed):
    if not isinstance(seed,dict):return None
    if seed.get("fallback_writer"):return seed["fallback_writer"]
    aid=seed.get("approval_id")
    if not aid:return None
    path=ROOT/"config/dynamic_backup_writers.json"
    if not path.is_file():return None
    cfg=json.loads(path.read_text(encoding="utf-8"))
    reserve=ROOT/"config/reserve_drafts.json"
    for writers in (cfg.get("writers",{}),cfg.get("writers_batch4",{}),
                    json.loads(reserve.read_text()) if reserve.exists() else {}):
        entry=writers.get(aid)
        if entry and entry.get("topic_id")==topic_id and entry.get("ayah_id")==seed.get("ayah_id") and entry.get("hadith_provider_id")==seed.get("hadith_provider_id"):
            return entry.get("writer")
    return None
def fallback_allowed(query,date,seed):
    if not seed or "fallback_writer" not in seed:return False
    admissions=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=?",[date])
    return admissions==[{"n":0}]
def generate(query,topic,date,*,budget,qfetch=None,hfetch=None,selected_seed=None,recovery_key=None,fallback_only=False):
    qfetch=qfetch or quran
    hfetch=hfetch or hadith
    key=recovery_key or ("PHASE14-"+date)
    if query("SELECT post_id FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN') LIMIT 1",[date]):
        print("PHASE14 SKIP_EXISTING_OR_UNCERTAIN");return False
    locked=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"date":date,"topic_id":topic["topic_id"],"publishable":False}),key,STAGE])
    seed=selected_seed if selected_seed is not None else settings()["candidate_seeds"].get(topic["topic_id"])
    fallback_w=dynamic_writer_for_seed(topic["topic_id"],seed)
    seeded=bool(fallback_only and fallback_w)
    if locked!=[{"run_id":key}]:
        # Recovery only for a recorded WRITER HOLD (zero or single failed admission) using verified pre-authored prose.
        # Never replay inference or a completed/uncertain generation.
        last=query("SELECT outcome,json_extract(detail,'$.failed_stage') AS failed_stage,json_extract(detail,'$.reason') AS reason FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id DESC LIMIT 1",[key,STAGE])
        if not last or last[0]["outcome"]!="HOLD":
            print("PHASE14 SKIP_ALREADY_ATTEMPTED");return False
        if query("SELECT 1 FROM execution_logs WHERE stage=? AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=? LIMIT 1",[STAGE,date]):
            print("PHASE14 SKIP_ALREADY_ATTEMPTED");return False
        failed_stage=last[0]["failed_stage"]
        reason=last[0]["reason"]
        if failed_stage=="WRITER" and fallback_allowed(query,date,seed):
            key+="-seed-recovery"
            recovery=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) AND NOT EXISTS(SELECT 1 FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=?) RETURNING run_id",[key,STAGE,canonical({"date":date,"topic_id":topic["topic_id"],"publishable":False}),key,STAGE,date])
            if recovery!=[{"run_id":key}]:
                print("PHASE14 SKIP_ALREADY_ATTEMPTED");return False
            seeded=True
        elif fallback_w and failed_stage=="WRITER":
            key+="-validated-seed"
            recovered=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"date":date,"topic_id":topic["topic_id"]}),key,STAGE])
            if not recovered:
                print("PHASE14 SKIP_ALREADY_ATTEMPTED");return False
            seeded=True
        else:
            print("PHASE14 SKIP_ALREADY_ATTEMPTED");return False
    state="WRITER"
    try:
        if not seeded:
            try:
                a,hid,w=proposal(model_json(budget("writer",MODELS["writer"],writer_payload(topic,seed))),seed)
            except (ce.EditorialError,SmokeError) as error:
                recoverable=(isinstance(error,ce.EditorialError) or str(error) in WRITER_RECOVERABLE_ERRORS)
                if not recoverable or not fallback_w:raise
                seeded=True
        if seeded:
            a,hid,w=proposal({"ayah_id":seed["ayah_id"],"hadith_provider_id":seed["hadith_provider_id"],"writer":fallback_w},seed)
        state="REFERENCE_HISTORY"
        if query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[a]) or query("SELECT source_record_id FROM used_hadiths WHERE source_record_id=?",[hid]):raise SmokeError("REFERENCE_REUSED")
        state="SOURCE_RETRIEVAL"
        s,v=map(int,a.split(":"));q=qfetch(s,v);h=hfetch(hid)
        meta=metadata(q,h,a,hid,seed)
        if seed and seed.get("status")=="REVIEWED_DYNAMIC" and meta!=seed["verified_source_metadata"]:raise SmokeError("DYNAMIC_SOURCE_CHANGED")
        state="ALIAS"
        aliases=query("SELECT canonical_id,collection_reference FROM hadith_alias_registry WHERE source_id=? AND source_record_id=? AND status='VERIFIED'",["hadeethenc-urdu-v1.36.0",hid])
        alias=aliases[0] if len(aliases)==1 else None
        if alias and query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=?",[alias["canonical_id"]]):raise SmokeError("CANONICAL_REUSED")
        if seed and alias and alias["canonical_id"]!=seed["canonical_id"]:raise SmokeError("CANONICAL_CONFLICT")
        state="CAPTION"
        display_ref=seed["collection_reference"] if seed else (alias["collection_reference"] if alias else "HadeethEnc "+hid)
        canonical_id=seed["canonical_id"] if seed else (alias["canonical_id"] if alias else "PENDING")
        if seed or alias:
            display_ref=verified_collection_reference(canonical_id, display_ref, a)
        display_h={**h,"reference":display_ref,"canonical_id":canonical_id}
        caption=format_reader_caption(w,q,display_h)
        state="PROSE_CRITIC"
        verdict="PENDING_PHASE15"
        # No source texts, notices, unreviewed images or approval material are written publicly.
        data={"date":date,"topic_id":topic["topic_id"],"source_metadata":meta,"alias_status":"VERIFIED" if alias else "PENDING","writer":w,"caption_preview":caption,"prose_critic":verdict,"relationship_status":"PENDING","production_gates":"HOLD"}
        if seed and seed.get("status")=="REVIEWED_DYNAMIC":data["source_pair_origin"]=seed["approval_id"]
        report(query,key,"DRAFT_REVIEW_REQUIRED" if verdict in ("PASS","NOT_RUN_BUDGET_HOLD","PENDING_PHASE15") else "PROSE_REJECTED",data)
        return True
    except Exception as error:
        report(query,key,"HOLD",{"date":date,"topic_id":topic["topic_id"],"failed_stage":state,"reason":safe_error(error)})
        return False
def recover_with_curated_stock(query,date,failed_topic_id,budget):
    if query("SELECT post_id FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN') LIMIT 1",[date]):
        return False
    if query("SELECT 1 FROM execution_logs WHERE stage IN ('PHASE14_PRIVATE_GENERATION','DAILY_BACKUP_DRAFT') AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=? LIMIT 1",[date]):
        return False
    fallback_key="PHASE14-"+date+"-fallback"
    if query("SELECT 1 FROM execution_logs WHERE run_id=? AND stage=? LIMIT 1",[fallback_key,STAGE]):
        return False
    from phase27_approved import available_pairs
    from phase6_registry_plan import history
    from topic_engine import load_library,select_daily
    base=settings()["candidate_seeds"]
    curated={};all_curated={}
    for tid,s in available_pairs(query,base):
        if not s.get("approval_id") and s.get("fallback_writer") and base.get(tid)==s:
            all_curated.setdefault(tid,s)
            if tid!=failed_topic_id:
                curated.setdefault(tid,s)
    pool=curated or all_curated
    if not pool:return False
    enabled={r["topic_id"] for r in query("SELECT topic_id FROM topics WHERE enabled=1")}
    lib=[{**t,"enabled":t["topic_id"] in enabled and t["topic_id"] in pool} for t in load_library()]
    selection=select_daily(date,lib,history(query),"phase14-fallback-"+date,history_complete=True)
    if selection["status"]!="SELECTED":return False
    fb_topic=selection["selected_topic"]
    return generate(query,fb_topic,date,budget=budget,selected_seed=pool[fb_topic["topic_id"]],recovery_key=fallback_key,fallback_only=True)
def rotate_topics(query,date,selected):
    """Prefer topics that have not already consumed a recent private run."""
    from phase6_registry_plan import history
    from topic_engine import load_library,select_daily
    enabled={r["topic_id"] for r in query("SELECT topic_id FROM topics WHERE enabled=1")}
    library=[{**r,"enabled":r["topic_id"] in enabled and r["topic_id"] in selected}
             for r in load_library()]
    result=select_daily(date,library,history(query),"phase9-"+date,history_complete=True)
    eligible={r["topic_id"] for r in result.get("candidate_pool",[])}
    recent=query("""SELECT json_extract(detail,'$.topic_id') AS topic_id,
                      MAX(json_extract(detail,'$.date')) AS last_date
                  FROM execution_logs
                  WHERE stage IN ('PHASE14_PRIVATE_GENERATION','DAILY_BACKUP_DRAFT')
                    AND outcome='DRAFT_REVIEW_REQUIRED'
                    AND json_extract(detail,'$.date') >= date(?,'-7 days')
                    AND json_extract(detail,'$.date') < ?
                  GROUP BY json_extract(detail,'$.topic_id')""",[date,date])
    last={r["topic_id"]:r["last_date"] for r in recent}
    oldest=min((last.get(t,"") for t in eligible),default="")
    return {t for t in eligible if last.get(t,"")==oldest}

def defer_next_generation(now,date):
    # Overnight recovery belongs to today's release. Starting tomorrow
    # before the UTC reset charges yesterday's ledger and can lock its critic.
    from zoneinfo import ZoneInfo
    local=now.astimezone(ZoneInfo("Asia/Kolkata"))
    return date==target_date(now) and local.hour<12

def main():
    settings()
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    now=dt.datetime.now(dt.timezone.utc)
    from phase9_daily import preparation_date
    date=preparation_date(query,now,target_date(now))
    if defer_next_generation(now,date):
        print("PHASE14 DEFER_TOMORROW_UNTIL_AFTER_MORNING_RECOVERY")
        return
    if query("SELECT 1 FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN') LIMIT 1",[date]):
        print("PHASE14 SKIP_EXISTING_OR_UNCERTAIN")
        return
    if query("""SELECT 1 FROM execution_logs WHERE stage='PHASE14_PRIVATE_GENERATION'
                AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=? LIMIT 1""",[date]):
        print("PHASE14 RESUME_EXISTING_DRAFT_IN_PHASE15")
        return
    refs=worker_check(config())
    from phase27_live_test import preferred_map
    selected=preferred_map(query,settings()["candidate_seeds"],date)
    eligible=rotate_topics(query,date,selected)
    print("PHASE14 VERIFIED_UNUSED_TOPIC_COUNT "+str(len(eligible)),flush=True)
    row=plan(query,refs,os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"],os.environ["GITHUB_SHA"],now,eligible_topic_ids=eligible,resume_current=date!=target_date(now))
    if row["state"]!="HOLD" or not row["topic_id"]:
        print("PHASE14 SKIP_NO_ELIGIBLE_TOPIC");return
    topic=json.loads(row["gate_report_json"])["selection"]["selected_topic"]
    if topic["topic_id"]!=row["topic_id"]:raise SmokeError("TOPIC_MISMATCH")
    budget=build(query,row["target_date"])
    if not generate(query,topic,row["target_date"],budget=budget,selected_seed=selected[topic["topic_id"]]):
        recover_with_curated_stock(query,row["target_date"],topic["topic_id"],budget)
if __name__=="__main__":
    try:main()
    except Exception:sys.exit("PHASE14 HOLD: preparation unavailable; no publication or blind retry")
