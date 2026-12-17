"""Issue fresh date-bound supervised pilot receipts. Never publish in this module.
Production mode outside the scoped pilot remains closed.
"""
import datetime as dt,hashlib,hmac,json,os,re,sys,time
from pathlib import Path
from zoneinfo import ZoneInfo
from phase20_reserve import ROOT,BASE,C,DATE,POST,KEY,GATES,IDS,assets,one,audit,need
from phase9_daily import canonical,sha,get
from phase15_review import load_candidate,exact_sources
from source_common import SourceError
from phase14_generation import settings as generation_settings
from phase17_compliance import full_caption
from caption_format import concise_caption
from phase10_release_preflight import tanzil_notice
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret,SmokeError
from phase16_semantic import validate_vectors
from topic_engine import cosine
P=json.loads((ROOT/"config/phase21_pilot.json").read_text())
def policy():
    need(P["enabled"] is True and P["allow_daily_upload"] is True and P["mode"]=="SUPERVISED_PILOT" and P["minimum_consecutive_reviewed_publications"]==2 and P["automatic_unrestricted_mode"] is False and P["automatic_regeneration"] is False and P["paid_fallback"] is False and P["require_exact_per_post_approval"] is True and P["require_previous_post_review"] is False and P["autonomous_after_reviewed_pilot"] is True,"PILOT_DISABLED")
def date_local(now):return now.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()
def allowed_window(now):
    n=now.astimezone(ZoneInfo("Asia/Kolkata"))
    return 480<=n.hour*60+n.minute<720
def seconds_to_release(now):
    local=now.astimezone(ZoneInfo("Asia/Kolkata"))
    return (local.replace(hour=8,minute=0,second=0,microsecond=0)-local).total_seconds()

def current_ready(query,date):
    rows=query("SELECT p.post_id,p.publish_date,p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON p.post_id=r.post_id AND p.publish_date=r.publish_date WHERE p.publish_date=?",[date])
    if not rows:return None
    need(len(rows)==1,"AMBIGUOUS_RESERVATION")
    p=rows[0]
    if p["state"]=="PUBLISHED":return None
    need(p["state"]=="READY","NOT_READY")
    return p
def review_ok(query,post):
    if post["post_id"]==P["first_post_id"]:
        return post["instagram_media_id"]==P["first_media_id"] and post["publish_date"]==P["pilot_start_date"] and bool(post["published_at"])
    rows=query("SELECT detail FROM execution_logs WHERE run_id=? AND stage='PILOT_POST_REVIEW' ORDER BY log_id DESC LIMIT 1",[post["post_id"]])
    if len(rows)!=1:return False
    r=json.loads(rows[0]["detail"])
    if not (r.get("decision")=="APPROVED" and r.get("instagram_media_id")==post["instagram_media_id"] and r.get("manifest_sha256")==post["manifest_sha256"] and r.get("post_id")==post["post_id"] and r.get("owner_attested") is True):return False
    logs=query("SELECT detail FROM execution_logs WHERE run_id=? AND stage='PILOT_PUBLICATION' AND outcome='PUBLISHED' ORDER BY log_id DESC LIMIT 1",[post["post_id"]])
    publication=json.loads(logs[0]["detail"]) if len(logs)==1 else {}
    return (publication.get("media_id")==post["instagram_media_id"] and publication.get("manifest_sha256")==post["manifest_sha256"] and publication.get("ai_label_status")=="VERIFIED") or r.get("ai_label_confirmed") is True
def history_status(query):
    rows=query("SELECT post_id,publish_date,state,instagram_media_id,published_at,manifest_sha256 FROM posts WHERE publish_date>=? ORDER BY publish_date DESC LIMIT 100",[P["pilot_start_date"]])
    published=[r for r in rows if r["state"]=="PUBLISHED"]
    streak=0;previous=None;reviewed=[];media=set()
    for r in published:
        day=dt.date.fromisoformat(r["publish_date"])
        if not r["instagram_media_id"] or not r["published_at"] or date_local(dt.datetime.fromisoformat(r["published_at"].replace("Z","+00:00")))!=r["publish_date"] or not review_ok(query,r) or previous is not None and (previous-day).days!=1:break
        if r["instagram_media_id"] in media:break
        if r["post_id"]!=P["first_post_id"]:
            try:
                a,_=approved_reservation(query,r)
                if a["manifest_sha256"]!=r["manifest_sha256"]:break
            except Exception:break
        media.add(r["instagram_media_id"]);reviewed.append({k:r[k] for k in ("post_id","publish_date","instagram_media_id","manifest_sha256")})
        streak+=1;previous=day
    uncertain=query("SELECT COUNT(*) AS n FROM posts WHERE state IN ('PUBLISHING','PUBLISH_UNCERTAIN')")[0]["n"]
    # A missed/failed date cannot be counted; qualification requires the last completed calendar day.
    today=date_local(dt.datetime.now(dt.timezone.utc))
    last=published[0]["publish_date"] if published else None
    recent=last in (today,(dt.date.fromisoformat(today)-dt.timedelta(days=1)).isoformat())
    return {"reviewed_streak":streak,"target":2,"published":len(published),"latest_published_date":last,"previous_review_ok":bool(published and review_ok(query,published[0])),"unresolved":uncertain,"pilot_pass":streak>=2 and uncertain==0 and recent,"reviewed_posts":reviewed[:2],"autonomous_enabled":False,"scoped_automatic_release_enabled":bool(P["autonomous_after_reviewed_pilot"] and launch_qualified(query)),"unrestricted_autonomous_enabled":False}
def launch_qualified(query):
    rows=query("SELECT post_id,publish_date,state,instagram_media_id,manifest_sha256,published_at FROM posts WHERE publish_date IN (?,?) ORDER BY publish_date",[P["pilot_start_date"],DATE])
    return (len(rows)==2 and [r["post_id"] for r in rows]==[P["first_post_id"], POST]
            and all(r["state"]=="PUBLISHED" and r["published_at"] and review_ok(query,r) for r in rows))

def approved_reservation(query,p,layout_staged=None):
    date=p["publish_date"]
    if p["post_id"]==POST and date==DATE:
        a=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE20_SUPERVISED_RESERVATION' AND outcome='READY'",[KEY])
        need(a["approval"]==C and a["scope"]=="EXACT_SUPERVISED_RELEASE_ONLY","SCOPED_APPROVAL")
        return a,C["relationship_id"]
    # Subsequent dates need a real, matching reservation/approval record from the
    # per-post release preparation path; no reuse of the 6 December attestation.
    a=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='DAILY_SUPERVISED_RESERVATION' AND outcome='READY'",[p["post_id"]])
    need(a.get("scope")=="DAILY_SUPERVISED_REVIEWED" and ((a.get("review_mode")=="AUTOMATED" and launch_qualified(query)) or (a.get("owner_attested") is True and a.get("independent_review_attested") is True)) and a.get("final_caption_review")=="PASS","DAILY_APPROVAL")
    from phase21_dec7_layout import POST as layout_post, DATE as layout_date, OLD, STAGE, EXPECTED_NOTICES
    if p["post_id"]==layout_post and date==layout_date:
        need(a["manifest_sha256"]==OLD and p["manifest_sha256"]!=OLD,"LAYOUT_REVISION_REQUIRED")
        revision=layout_staged if layout_staged is not None else audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage=? AND outcome='VERIFIED'",[layout_post,STAGE])
        need(revision.get("old_manifest_sha256")==OLD and revision.get("new_manifest_sha256")==p["manifest_sha256"] and revision.get("caption_sha256")==a["caption_sha256"] and revision.get("notice_sha256")==EXPECTED_NOTICES and revision.get("owner_layout_decision")=="FIVE_SLIDES_ACCEPT_DELAY","LAYOUT_APPROVAL")
        a={**a,"manifest_sha256":revision["new_manifest_sha256"],"layout_revision":revision}
    return a,a["relationship_id"]
def verify(query,date,*,staged=None):
    policy()
    status=history_status(query)
    p=current_ready(query,date) if staged is None else staged[0]
    if staged is not None:
        from phase21_dec7_layout import POST as layout_post, DATE as layout_date
        need(p["post_id"]==layout_post and p["publish_date"]==date==layout_date and p["state"]=="READY","LAYOUT_STAGED_SCOPE")
    if p is None:return None,status
    need(status["unresolved"]==0 and (launch_qualified(query) if date>DATE else status["previous_review_ok"]),"PREVIOUS_REVIEW_OR_UNCERTAIN")
    a,relid=approved_reservation(query,p,staged[1] if staged is not None else None)
    need(a["manifest_sha256"]==p["manifest_sha256"],"RESERVATION_HASH")
    for gate in GATES:
        need(one(query,"SELECT outcome FROM verification_logs WHERE post_id=? AND gate=? ORDER BY log_id DESC LIMIT 1",[p["post_id"],gate])["outcome"]=="PASS","CURRENT_GATE")
    raw,k=get(BASE+"manifest/"+date+".json",65536)
    need(k=="application/json" and sha(raw)==p["manifest_sha256"],"PUBLIC_MANIFEST_HASH")
    m=json.loads(raw)
    need(m["kind"]=="VERIFIED_SOURCE" and m["status"]=="READY" and m["publishable"] is True and m["verification_status"]=="PASS" and m["post_id"]==p["post_id"] and m["post_date"]==date and m["source_ids"]==IDS and len(m["slides"])==(5 if p["post_id"]==POST or "layout_revision" in a else 6),"MANIFEST")
    for i,row in enumerate(m["slides"],1):
        need(row["position"]==i and row["url"]==BASE+"media/"+date+"/slide-"+str(i)+".jpg" and row["dimensions"]==[1080,1350],"SLIDE_PATH")
    if "layout_revision" in a:need(m["slides"][-1]["sha256"]==a["layout_revision"]["fifth_sha256"],"LAYOUT_FIFTH_HASH")
    assets(m)
    d,digest=load_candidate(query,date)
    need(digest==a["draft_sha256"]==m["draft_sha256"],"DRAFT_HASH")
    meta=d["source_metadata"]
    from phase27_approved import seed_for_draft
    seed=seed_for_draft(query,generation_settings()["candidate_seeds"],d)
    q,h=exact_sources(d,seed)
    alias=one(query,"SELECT canonical_id,status,collection_reference FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[IDS[2],meta["hadith_provider_id"]])
    canonical_id=a.get("canonical_id",meta["canonical_candidate"])
    need(alias["canonical_id"]==canonical_id and alias["status"]=="VERIFIED" and bool(canonical_id),"CURRENT_ALIAS")
    caption_d={**d,"source_metadata":{**meta,"canonical_candidate":canonical_id}}
    if p["post_id"]==POST:
        caption,_=full_caption(caption_d,q,h,tanzil_notice().decode("utf-8"))
    else:
        caption=concise_caption(d["writer"]["caption"],meta["ayah_id"],a.get("display_reference",alias["collection_reference"]))
    need(caption==m["caption"] and sha(caption.encode())==a["caption_sha256"]==m["caption_sha256"] and len(caption)<=2200,"CURRENT_CAPTION")
    for sid,version in zip(IDS,("1.1",q["version"],h["version"])):
        r=one(query,"SELECT rights_status,social_media_allowed,commercial_allowed,roman_script_allowed,source_version FROM source_registry WHERE source_id=?",[sid])
        need(r=={"rights_status":"APPROVED","social_media_allowed":1,"commercial_allowed":0,"roman_script_allowed":0,"source_version":version},"CURRENT_RIGHTS")
    rel=one(query,"SELECT status,topic_id,ayah_id,canonical_hadith_id FROM editorial_relationships WHERE relationship_id=?",[relid])
    need(rel=={"status":"APPROVED","topic_id":d["topic_id"],"ayah_id":meta["ayah_id"],"canonical_hadith_id":canonical_id},"CURRENT_RELATIONSHIP")
    need(one(query,"SELECT post_id,text_sha256 FROM used_ayahs WHERE ayah_id=?",[meta["ayah_id"]])=={"post_id":p["post_id"],"text_sha256":meta["quran_arabic_sha256"]},"AYAH_LOCK")
    need(one(query,"SELECT post_id,text_sha256 FROM used_hadiths WHERE canonical_id=?",[canonical_id])=={"post_id":p["post_id"],"text_sha256":meta["hadith_urdu_sha256"]},"HADITH_LOCK")
    sem=one(query,"SELECT embedding_model,embedding_json,similarity_status FROM post_topic_metadata WHERE post_id=?",[p["post_id"]])
    need(sem["embedding_model"]=="@cf/baai/bge-m3" and sem["similarity_status"]=="PASS","SEMANTIC_MODEL")
    vector=validate_vectors({"data":[json.loads(sem["embedding_json"])]},1)[0]
    hist=query("SELECT p.post_id,m.embedding_model,m.embedding_json FROM posts p LEFT JOIN post_topic_metadata m ON p.post_id=m.post_id WHERE p.state='PUBLISHED' ORDER BY p.post_id")
    need([r["post_id"] for r in hist]==sorted(a["history_ids"]),"HISTORY_CHANGED")
    from phase28_memory import daily_thresholds
    review,_=daily_thresholds()
    for r in hist:
        need(r["embedding_model"]==sem["embedding_model"] and cosine(vector,validate_vectors({"data":[json.loads(r["embedding_json"])]},1)[0])<review,"SEMANTIC_RECHECK")
    screens=query("SELECT detail FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC' AND outcome='SCREEN_PASS' AND json_extract(detail,'$.date')=? LIMIT 2",[date])
    need(len(screens)<=1,"SCREEN_EVIDENCE_AMBIGUOUS")
    if screens:
        screen=json.loads(screens[0]["detail"])
        if "semantic_snapshot" in screen:
            from phase28_memory import recheck
            from phase6_registry_plan import history
            need(screen["embedding"]==vector,"RESERVATION_EMBEDDING_CHANGED")
            recheck(query,d,screen,[r for r in history(query) if r["state"]=="PUBLISHED"],vector)
    return {"kind":"VERIFIED_SOURCE","status":"READY","scope":"DAILY_SUPERVISED_PILOT","post_id":p["post_id"],"publish_date":date,"manifest_sha256":p["manifest_sha256"],"quran_source_id":IDS[0],"translation_source_id":IDS[1],"hadith":{"source_id":IDS[2]},"gates":dict.fromkeys(GATES,"PASS")},status
def transient_upstream_error(exc):
    msg=str(exc)
    if isinstance(exc,SmokeError):
        return msg=="Bounded HTTPS request failed"
    if isinstance(exc,SourceError):
        return any(tok in msg for tok in ("network failure","unavailable","retry window")) or bool(re.search(r"HTTP (429|5\d\d)\b",msg))
    return False
def verify_with_retry(query,date,attempts=3):
    for attempt in range(attempts):
        try:
            return verify(query,date)
        except (SourceError,SmokeError) as exc:
            if not transient_upstream_error(exc) or attempt+1>=attempts:
                raise
            time.sleep(2**attempt)
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token);query=lambda sql,params=None:remote(db,token,sql,params)
    now=dt.datetime.now(dt.timezone.utc);live=os.environ.get("PILOT_LIVE_REQUEST")=="true"
    status=history_status(query)
    if os.environ.get("PILOT_STATUS_ONLY")=="true":
        policy()
        print("PILOT_STATUS "+canonical(status),flush=True)
        if status["pilot_pass"]:
            detail=canonical({"scope":"TWO_DAY_SUPERVISED_PILOT","outcome":"PILOT_PASSED","evidence":status["reviewed_posts"],"global_autonomous_enabled":False,"scoped_automatic_release_enabled":True,"per_post_exact_evidence_required":True,"per_post_human_review_required":False})
            key="PILOT-QUALIFIED-"+sha(detail.encode())[:24]
            query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,'PILOT_QUALIFICATION','PASS',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PILOT_QUALIFICATION')",[key,detail,key])
            print("PILOT QUALIFIED; supervised production pilot passed",flush=True)
        return
    today_check=os.environ.get("PILOT_PREFLIGHT_TODAY")=="true"
    date=date_local(now) if live or today_check else (dt.date.fromisoformat(date_local(now))+dt.timedelta(days=1)).isoformat()
    requested=os.environ.get("PILOT_RELEASE_DATE","")
    if live and requested and requested!=date:
        # Delayed dispatch for a date that has already rolled over: an expected
        # skip, not a failure. The scheduler re-dispatches on its live ticks.
        print("::warning::PILOT HOLD STALE_DISPATCH_DATE");return
    warmup=live and os.environ.get("PILOT_WARMUP")=="true" and 0<seconds_to_release(now)<=420
    if live and not warmup and not allowed_window(now):print("PILOT OUTSIDE_WINDOW");return
    try:
        candidate,status=verify_with_retry(query,date)
    except (SourceError,SmokeError) as exc:
        if not live and transient_upstream_error(exc):
            # Read-only afternoon/morning preflights skip transient upstream outages
            # with a warning instead of firing false mobile failure alerts; live
            # publish windows retry strictly and alert if still blocked.
            print(f"::warning::PILOT PREFLIGHT_UPSTREAM_TRANSIENT {type(exc).__name__}: {exc}",flush=True)
            return
        raise
    print("PILOT_STATUS "+canonical(status),flush=True)
    if not candidate:
        if (today_check or live) and not query("SELECT post_id FROM posts WHERE publish_date=? AND state='PUBLISHED'",[date]):
            if live:raise SmokeError("TODAY_NOT_READY")
            # Read-only preflight finding no READY post is an expected HOLD
            # (Phase30/26 remain the missing-publication alerts), not a crash.
            print("::warning::PILOT HOLD TODAY_NOT_READY");return
        print("PILOT NO_READY_POST_OR_ALREADY_PUBLISHED");return
    if not live:print("PILOT READ_ONLY_PREFLIGHT_PASS "+date);return
    key=hmac.new(secret("INTERNAL_APP_SECRET").encode(),b"DEENFLOW_DAILY_SUPERVISED_PILOT_V1",hashlib.sha256).hexdigest()
    issued=int(dt.datetime.now(dt.timezone.utc).timestamp()*1000);expires=issued+900000;pd=sha(canonical(candidate).encode())
    sig=hmac.new(key.encode(),f"DEENFLOW_READY_V1\n{pd}\n{issued}\n{expires}".encode(),hashlib.sha256).hexdigest()
    receipt={"version":1,"purpose":"DEENFLOW_READY","payload_sha256":pd,"issued_at":issued,"expires_at":expires,"signature":sig}
    path=Path(os.environ["RUNNER_TEMP"])/"pilot-live-receipt.json"
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:f.write(canonical({"candidate":candidate,"receipt":receipt}))
    print("PILOT FRESH_RECEIPT_ISSUED",flush=True)
    if warmup:
        import time
        remaining=seconds_to_release(dt.datetime.now(dt.timezone.utc))
        if 0<remaining<=420:time.sleep(remaining)
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PILOT HOLD "+(str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__))
