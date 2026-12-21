"""Phase 30: independent read-only production QA. No AI or publishing mutation."""
import datetime as dt,json,os,re,sys
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","research","topics","editorial","visual"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,SmokeError
from phase9_budget import LIMITS
from phase9_live_budget import APP_CAP
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
from phase27_verification import rights_ok
from phase27_approved import approved_pairs,available_pairs
from phase14_generation import settings
from source_common import SourceError
from phase21_pilot import verify,launch_qualified,policy,GATES
from phase28_readiness import run as semantic_readiness
from phase29_direct_approval import STAGE as DIRECT,admitted_pairs,PREPARED

def need(ok,reason):
    if not ok:raise SmokeError(reason)
def read_only(fn):
    def query(sql,params=None):
        need(isinstance(sql,str) and re.match(r"^\s*SELECT\b",sql,re.I) and ";" not in sql,"READ_ONLY_QUERY_REQUIRED")
        return fn(sql,params)
    return query
def uniqueness(query):
    for field in ("publish_date","instagram_media_id","idempotency_key"):
        rows=query("SELECT "+field+" FROM posts WHERE "+field+" IS NOT NULL GROUP BY "+field+" HAVING COUNT(*)>1 LIMIT 1")
        need(not rows,"DUPLICATE_POST_IDENTITY")
    need(not query("SELECT p.post_id FROM posts p WHERE p.state='PUBLISHED' AND (p.instagram_media_id IS NULL OR p.published_at IS NULL) LIMIT 1"),"MISSING_PUBLICATION_RECEIPT")
    need(not query("SELECT p.post_id FROM posts p LEFT JOIN reservations r ON p.post_id=r.post_id AND p.publish_date=r.publish_date WHERE p.state='READY' AND r.post_id IS NULL LIMIT 1"),"UNBOUND_READY")
    need(not query("SELECT r.post_id FROM reservations r LEFT JOIN posts p ON p.post_id=r.post_id AND p.publish_date=r.publish_date WHERE p.post_id IS NULL LIMIT 1"),"ORPHAN_RESERVATION")
    return {"post_identity":"PASS","reservation_binding":"PASS"}
def budget(query,now):
    utc=now.astimezone(dt.timezone.utc).date().isoformat()
    local=now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    lower=min(utc,local.isoformat())
    rows=query("SELECT json_extract(detail,'$.role') AS role,json_extract(detail,'$.post_date') AS day,COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')>=? GROUP BY role,day",[lower])
    need(all(r["role"] in LIMITS and type(r["n"]) is int and 0<r["n"]<=LIMITS[r["role"]] for r in rows),"ROLE_BUDGET_EXCEEDED")
    totals=query("SELECT COUNT(*) AS n,COALESCE(SUM(json_extract(detail,'$.upper_neurons')),0) AS neurons,SUM(CASE WHEN json_type(detail,'$.upper_neurons')='integer' AND json_extract(detail,'$.upper_neurons')>0 THEN 0 ELSE 1 END) AS malformed FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.utc_day')=?",[utc])
    need(len(totals)==1 and totals[0]["malformed"] in (0,None) and type(totals[0]["neurons"]) is int and 0<=totals[0]["neurons"]<=APP_CAP,"APP_BUDGET_EXCEEDED")
    return {"utc_day":utc,"admission_count":totals[0]["n"],"admitted_estimated_neurons":totals[0]["neurons"],"application_cap":APP_CAP,"provider_billing_not_asserted":True}
def sources(query):
    need(rights_ok(query),"SOURCE_RIGHTS_HOLD")
    base=settings()["candidate_seeds"]
    all_approved=approved_pairs(query);stock=available_pairs(query,base)
    ids=[s["approval_id"] for _,s in all_approved]
    need(len(ids)==len(set(ids)),"DUPLICATE_APPROVAL_ORIGIN")
    for field in ("ayah_id","hadith_provider_id","canonical_id"):
        values=[s[field] for _,s in stock]
        need(len(values)==len(set(values)),"DUPLICATE_ELIGIBLE_SOURCE")
    direct=admitted_pairs(query)
    need(all(s.get("automated_evidence_guardrails") and s.get("approval_basis") for _,s in direct),"DIRECT_GUARDRAILS_MISSING")
    # Replay one currently available machine-admitted pair through the real provider and writer paths.
    direct_origins={s["approval_id"] for _,s in direct}
    replayed=None
    for topic,seed in reversed(stock):
        origin=seed.get("approval_id")
        if origin not in direct_origins:continue
        from phase29_direct_approval import prove
        from phase27_approved import seed_for_draft
        from phase14_generation import writer_payload
        from phase15_review import exact_sources
        c,ev,proof=prove(query,origin)
        receipt=query("SELECT detail FROM execution_logs WHERE run_id=? AND stage=? AND outcome='APPROVED'",[origin,DIRECT])
        need(len(receipt)==1 and proof==json.loads(receipt[0]["detail"])["proof"],"DIRECT_SOURCE_PROOF_CHANGED")
        draft={"topic_id":topic,"source_pair_origin":origin,"source_metadata":seed["verified_source_metadata"]}
        need(seed_for_draft(query,base,draft)==seed,"DIRECT_DRAFT_BINDING")
        exact_sources(draft,seed)
        payload=writer_payload({"topic_id":topic,"title":"","research_objective":""},seed)
        need(json.loads(payload["messages"][1]["content"])["fixed_candidate"]["automated_evidence_guardrails"]==seed["automated_evidence_guardrails"],"DIRECT_WRITER_BINDING")
        replayed={"ayah_id":c["ayah_id"],"canonical_id":ev["canonical_id"],"approval_basis":seed["approval_basis"]}
        break
    partial=query("SELECT COUNT(*) AS n FROM execution_logs p WHERE p.stage=? AND p.outcome='PREPARED' AND NOT EXISTS(SELECT 1 FROM execution_logs a WHERE a.run_id=p.run_id AND a.stage=? AND a.outcome IN ('APPROVED','REVOKED'))",[PREPARED,DIRECT])[0]["n"]
    shadow=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE29_EDITORIAL_SHADOW' AND (COALESCE(json_extract(detail,'$.production_eligible'),1)<>0 OR COALESCE(json_extract(detail,'$.qualified_religious_review'),1)<>0 OR COALESCE(json_extract(detail,'$.source_text_to_ai'),1)<>0)")[0]["n"]
    need(shadow==0,"SHADOW_PROVENANCE")
    return {"verified_unused_pairs":len(stock),"dynamic_approved_pairs":len(all_approved),"direct_approved_pairs":len(direct),"verified_direct_source_replay":replayed,"unresolved_prepared_receipts":partial}
def publication(query,now,verify_fn=verify):
    policy()
    need(launch_qualified(query),"SCOPED_LAUNCH_NOT_QUALIFIED")
    local=now.astimezone(ZoneInfo("Asia/Kolkata"))
    today=local.date().isoformat();tomorrow=(local.date()+dt.timedelta(days=1)).isoformat()
    need(not query("SELECT post_id FROM posts WHERE state IN ('PUBLISHING','PUBLISH_UNCERTAIN') LIMIT 1"),"UNRESOLVED_PUBLICATION")
    rows=query("SELECT post_id,publish_date,state FROM posts WHERE publish_date IN (?,?) ORDER BY publish_date",[today,tomorrow])
    bydate={r["publish_date"]:r for r in rows}
    need(len(bydate)==len(rows),"DUPLICATE_DATE")
    current=bydate.get(today,{}).get("state","MISSING")
    next_state=bydate.get(tomorrow,{}).get("state","MISSING")
    # A missed delivery must never prevent the independent next-day preflight.
    missed=local.hour>=12 and current!="PUBLISHED"
    if local.hour>=22:need(next_state=="READY","NEXT_DATE_NOT_READY")
    checked=[]
    # Only verify one upcoming reservation at a time, no Meta mutation.
    for date in (today,tomorrow):
        if bydate.get(date,{}).get("state")!="READY":continue
        data,_=verify_fn(query,date)
        need(data and data["post_id"]==bydate[date]["post_id"] and data["publish_date"]==date and data["gates"]==dict.fromkeys(GATES,"PASS"),"READY_GATE_BINDING")
        checked.append(date);break
    if missed:
        need(current=="MISSING" and tomorrow in checked,"TODAY_PUBLICATION_MISSING")
    return {"delivery_missed":missed,"today":today,"today_state":current,"tomorrow":tomorrow,"tomorrow_state":next_state,"verified_ready_dates":checked,"verified_gate_count":len(GATES) if checked else 0,"actual_publication_performed":False}
def run(query,now):
    query=read_only(query)
    result={"phase":30,"scope":"READ_ONLY_LIVE_QA","checks":{},"warnings":[],"publication_changes":False,"production_writes":False,"ai_calls":0}
    checks=(("identity_and_reservations",lambda:uniqueness(query)),("budget_admissions",lambda:budget(query,now)),("source_and_approval_inventory",lambda:sources(query)),("publication_readiness",lambda:publication(query,now)),("semantic_integrity_and_calibration",lambda:semantic_readiness(query)))
    for name,fn in checks:
        try:result["checks"][name]={"status":"PASS","evidence":fn()}
        except Exception as err:
            # Only short machine codes; never raw source text, URLs, credentials or API responses.
            reason=str(err) if isinstance(err,SmokeError) and re.fullmatch("[A-Z0-9_]{1,90}",str(err)) else type(err).__name__
            if isinstance(err,SourceError):
                trace=err.__traceback__
                while trace.tb_next:trace=trace.tb_next
                reason="SOURCE_"+Path(trace.tb_frame.f_code.co_filename).stem.upper()+"_"+str(trace.tb_lineno)
                safe=re.fullmatch(r"(?:QURANENC|HADEETHENC|Official export|Source) (?:HTTP|network failure)(?: [0-9]{1,3})?",str(err))
                if safe:reason+="_"+safe.group().upper().replace(" ","_")
            result["checks"][name]={"status":"FAIL","reason":reason}
    if result["checks"]["publication_readiness"].get("evidence",{}).get("delivery_missed"):
        result["warnings"].append("TODAY_PUBLICATION_MISSING")
    stock=result["checks"]["source_and_approval_inventory"].get("evidence",{})
    if stock.get("verified_unused_pairs",0)<14:result["warnings"].append("LOW_SOURCE_BUFFER")
    if not stock.get("direct_approved_pairs"):result["warnings"].append("NO_REAL_DIRECT_APPROVAL_YET")
    if stock.get("unresolved_prepared_receipts"):result["warnings"].append("PREPARED_RECEIPT_RETRY_PENDING")
    sem=result["checks"]["semantic_integrity_and_calibration"].get("evidence",{})
    if sem.get("readiness")!="READY_FOR_CONTROLLED_PROMOTION_REVIEW":result["warnings"].append("SEMANTIC_CALIBRATION_PENDING")
    result["status"]="PASS" if all(x["status"]=="PASS" for x in result["checks"].values()) else "FAIL"
    if result["status"]=="PASS" and "TODAY_PUBLICATION_MISSING" in result["warnings"]:
        result["status"]="DEGRADED"
    result["full_production_certification"]=False
    return result
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    r=run(lambda sql,params=None:remote(db,token,sql,params),dt.datetime.now(dt.timezone.utc))
    path=Path(os.environ.get("RUNNER_TEMP","."))/"phase30-qa-report.json"
    path.write_text(json.dumps(r,indent=2,ensure_ascii=True)+"\n")
    print("PHASE30 QA "+canonical(r),flush=True)
    if r["status"]=="DEGRADED":
        print("::warning::Missed delivery today. Upcoming release passed independent preflight.")
    elif r["status"]!="PASS":sys.exit("PHASE30 QA FAILED")
if __name__=="__main__":main()
