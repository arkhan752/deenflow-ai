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
    return ce.strict_json(raw)
def proposal(raw,seed=None):
    obj=ce.strict_json(raw)
    if set(obj)!={"ayah_id","hadith_provider_id","writer"}:raise SmokeError("PROPOSAL_SCHEMA")
    a,h=obj["ayah_id"],obj["hadith_provider_id"]
    if not isinstance(a,str) or not re.fullmatch(r"[1-9][0-9]{0,2}:[1-9][0-9]{0,2}",a) or not isinstance(h,str) or not re.fullmatch(r"[1-9][0-9]{0,8}",h):
        raise SmokeError("PROPOSAL_ID")
    if seed and (a!=seed["ayah_id"] or h!=seed["hadith_provider_id"]):raise SmokeError("SEED_REFERENCE_CHANGED")
    w=ce.validate_writer(obj["writer"])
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
    instruction="You are drafting original Roman Urdu educational copy for private review only. The following writer rules apply to the nested writer object. Do not output quotations, scripture, translations, legal rulings or grading. Use only the original topic/brief; no claims about exact evidence. Return one JSON object with exactly ayah_id (string), hadith_provider_id (string) and writer (nested DRAFT object). If fixed IDs supplied, copy them exactly. Otherwise suggest ONE Quran surah:ayah and ONE HadeethEnc numeric record ID as unverified leads only. Never imply a source was verified. If uncertain output {\\\"status\\\":\\\"REJECT\\\"}.\n"+style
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
def fallback_allowed(query,date,seed):
    if not seed or "fallback_writer" not in seed:return False
    admissions=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=?",[date])
    return admissions==[{"n":0}]
def generate(query,topic,date,*,budget,qfetch=quran,hfetch=hadith,selected_seed=None):
    key="PHASE14-"+date
    if query("SELECT post_id FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN') LIMIT 1",[date]):
        print("PHASE14 SKIP_EXISTING_OR_UNCERTAIN");return
    locked=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"date":date,"topic_id":topic["topic_id"],"publishable":False}),key,STAGE])
    seed=selected_seed if selected_seed is not None else settings()["candidate_seeds"].get(topic["topic_id"])
    seeded=False
    if locked!=[{"run_id":key}]:
        # Recovery only for a recorded pre-inference HOLD with zero AI admissions.
        # Never replay inference or a completed/uncertain generation.
        last=query("SELECT outcome,json_extract(detail,'$.failed_stage') AS failed_stage,json_extract(detail,'$.reason') AS reason FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id DESC LIMIT 1",[key,STAGE])
        previous=[{"outcome":r["outcome"],"failed_stage":r["failed_stage"]} for r in last]
        schema_hold=[{"outcome":r["outcome"],"reason":r["reason"]} for r in last]
        if seed and seed.get("fallback_writer") and schema_hold==[{"outcome":"HOLD","reason":"PROPOSAL_SCHEMA"}]:
            key+="-validated-seed"
            recovered=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,STAGE,canonical({"date":date,"topic_id":topic["topic_id"]}),key,STAGE])
            if not recovered:return
            seeded=True
        elif previous!=[{"outcome":"HOLD","failed_stage":"WRITER"}] or not fallback_allowed(query,date,seed):
            print("PHASE14 SKIP_ALREADY_ATTEMPTED");return
        else:
            key+="-seed-recovery"
            recovery=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) AND NOT EXISTS(SELECT 1 FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=?) RETURNING run_id",[key,STAGE,canonical({"date":date,"topic_id":topic["topic_id"],"publishable":False}),key,STAGE,date])
            if recovery!=[{"run_id":key}]:
                print("PHASE14 SKIP_ALREADY_ATTEMPTED");return
            seeded=True
    state="WRITER"
    try:
        if not seeded:
            try:
                a,hid,w=proposal(model_json(budget("writer",MODELS["writer"],writer_payload(topic,seed))),seed)
            except SmokeError as error:
                if str(error)!="AI_ANALYTICS_INCOMPLETE" or not fallback_allowed(query,date,seed):raise
                seeded=True
        if seeded:
            a,hid,w=proposal({"ayah_id":seed["ayah_id"],"hadith_provider_id":seed["hadith_provider_id"],"writer":seed["fallback_writer"]},seed)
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
    except Exception as error:
        safe=str(error) if isinstance(error,SmokeError) and str(error) in ("AI_ANALYTICS_INCOMPLETE","AI_FREE_PLAN_NOT_CONFIRMED","AI_USAGE_UNKNOWN","AI_ANALYTICS_PERMISSION_REQUIRED","AI_ANALYTICS_SCHEMA_REJECTED","PROPOSAL_SCHEMA","PROPOSAL_ID","SOURCE_CANONICAL_REFERENCE_MISMATCH","SOURCE_ID_OR_GRADE","SOURCE_HASH","SOURCE_METADATA","REFERENCE_REUSED","CANONICAL_REUSED") else type(error).__name__
        report(query,key,"HOLD",{"date":date,"topic_id":topic["topic_id"],"failed_stage":state,"reason":safe})
def main():
    settings()
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    now=dt.datetime.now(dt.timezone.utc)
    refs=worker_check(config())
    from phase27_live_test import preferred_map
    selected=preferred_map(query,settings()["candidate_seeds"],target_date(now))
    eligible=set(selected)
    print("PHASE14 VERIFIED_UNUSED_TOPIC_COUNT "+str(len(eligible)),flush=True)
    row=plan(query,refs,os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"],os.environ["GITHUB_SHA"],now,eligible_topic_ids=eligible)
    if row["state"]!="HOLD" or not row["topic_id"]:
        print("PHASE14 SKIP_NO_ELIGIBLE_TOPIC");return
    topic=json.loads(row["gate_report_json"])["selection"]["selected_topic"]
    if topic["topic_id"]!=row["topic_id"]:raise SmokeError("TOPIC_MISMATCH")
    generate(query,topic,row["target_date"],budget=build(query,row["target_date"]),selected_seed=selected[topic["topic_id"]])
if __name__=="__main__":
    try:main()
    except Exception:sys.exit("PHASE14 HOLD: preparation unavailable; no publication or blind retry")
