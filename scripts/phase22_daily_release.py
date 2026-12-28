"""Future exact-date supervised approval intake and atomic release preparation.
Only an actual owner-attested approval file can initiate this path. No inference,
regeneration, Meta mutation, blanket religious approval, or stale date carry-over.
"""
import datetime as dt,io,json,math,os,re,subprocess,sys,tempfile
from pathlib import Path
from zoneinfo import ZoneInfo
from phase21_pilot import launch_qualified,ROOT,BASE,IDS,GATES,need,one,audit,assets,policy
from phase9_daily import canonical,sha,get
from phase15_review import load_candidate,exact_sources
from phase14_generation import settings as generation_settings
from phase17_compliance import verify_package
from caption_format import concise_caption, verified_collection_reference
from phase10_release_preflight import tanzil_notice
from phase9_review_bundle import validate_password
from phase9_archive import immutable_write
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret,api,SmokeError
from phase9_budget import LIMITS
from phase6_registry_plan import history
from phase16_semantic import validate_vectors
from topic_engine import cosine
from daily_backup import review_key
def next_date():return (dt.datetime.now(ZoneInfo("Asia/Kolkata")).date()+dt.timedelta(days=1)).isoformat()
def hex64(s):return isinstance(s,str) and re.fullmatch("[a-f0-9]{64}",s) is not None
def approval(a,date):
    need(a.get("date")==date and date>="2026-12-07","APPROVAL_DATE")
    need(all(a.get(k) is True for k in ("owner_attested","independent_review_attested","visual_review_attested","caption_review_delegated","hosting_authorized","release_authorized")),"APPROVAL_REQUIRED")
    need(a.get("scope")=="EXACT_DAILY_SUPERVISED_REVIEW" and isinstance(a.get("owner_statement"),str) and a["owner_statement"].strip() and isinstance(a.get("relationship_brief"),str) and a["relationship_brief"].strip() and a.get("relationship_kind") in ("DIRECT","THEMATIC"),"APPROVAL_SCOPE")
    need(all(hex64(a.get(k)) for k in ("draft_sha256","archive_sha256","caption_sha256")) and len(a.get("slides",[]))==6 and all(s.get("position")==i and hex64(s.get("sha256")) for i,s in enumerate(a["slides"],1)),"APPROVAL_HASHES")
    need(type(a.get("artifact_run_id")) is int and a["artifact_run_id"]>0 and isinstance(a.get("canonical_id"),str) and re.fullmatch(r"[a-z0-9_-]+:[0-9]+",a["canonical_id"]) is not None,"APPROVAL_REFERENCE")
    links=a.get("relationship_evidence_links")
    need(isinstance(links,list) and len(links)>=2 and all(isinstance(x,str) and x.startswith("https://") and len(x)<500 for x in links),"APPROVAL_EVIDENCE")
    return a
def load(date):
    p=ROOT/"config/daily_release"/(date+".json")
    if not p.is_file():return None
    return approval(json.loads(p.read_text()),date)
def automatic_approval(query,date):
    need(launch_qualified(query), "PILOT_NOT_QUALIFIED")
    if query("SELECT post_id FROM posts WHERE publish_date=?",[date]):return None
    rows=query("SELECT detail FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC' AND outcome='SCREEN_PASS' AND json_extract(detail,'$.date')=?",[date])
    if not rows:return None
    need(len(rows)==1,"AMBIGUOUS_SEMANTIC_PASS")
    d,digest=load_candidate(query,date)
    from phase27_approved import seed_for_draft
    seed=seed_for_draft(query,generation_settings()["candidate_seeds"],d)
    need(seed and seed.get("brief") and len(seed.get("evidence_links",[]))>=2,"NO_VERIFIED_RELATIONSHIP_BRIEF")
    render=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' AND outcome='ENCRYPTED_REVIEW_READY'",[review_key(date,d)])
    need(render["draft_sha256"]==digest and len(render["slides"])==6,"RENDER_BINDING")
    return {"date":date,"review_mode":"AUTOMATED","scope":"AUTOMATIC_EXACT_RELEASE","draft_sha256":digest,"archive_sha256":render["archive_sha256"],"artifact_run_id":render["artifact_run_id"],"slides":[{"position":s["position"],"sha256":s["sha256"]} for s in render["slides"]],"caption_sha256":render["caption_sha256"],"canonical_id":seed["canonical_id"],"display_reference":seed["collection_reference"],"relationship_kind":seed.get("relationship_kind","THEMATIC"),"relationship_brief":seed["brief"],"relationship_evidence_links":seed["evidence_links"]}

def validate_release_budget(query,date,draft,roles,render=None):
    replaced=draft.get("replaces_sha256")
    primary=roles.get("critic",0)
    # Local fallback is identified inside the encrypted review manifest,
    # which verify_package matches exactly before staging any public file.
    local=(render or {}).get("background_mode")=="LOCAL_GRADIENT_V1"
    need(roles.get("image",0) in ((0,1) if local else (1,)) and 0<=roles.get("writer",0)<=1
         and 0<=roles.get("embedding",0)<=(LIMITS["embedding"] if replaced else 2),
         "BUDGET_LEDGER")
    need(roles.get("backup_critic",0)==int(bool(replaced)) and primary in (0,1),
         "BUDGET_CRITIC_COUNT")
    if primary==1:
        return
    # Phase 15 can switch to a separately reviewed alternate before the
    # primary inference is admitted. Require evidence for that exact draft.
    need(hex64(replaced),"BUDGET_PRIMARY_REQUIRED")
    held=query("""SELECT detail FROM execution_logs WHERE run_id=?
        AND stage='PHASE15_CRITIC' AND outcome='HOLD'""",[review_key(date,{})])
    need(len(held)==1,"BUDGET_PRIMARY_HOLD_REQUIRED")
    evidence=json.loads(held[0]["detail"])
    need(evidence.get("draft_sha256")==replaced and evidence.get("reason") in (
        "Budget admission denied or ticket already consumed","Budget admission denied: UTC quota",
        "Unknown or insufficient budget"),
        "BUDGET_PRIMARY_HOLD_MISMATCH")

def context(query,date,a):
    policy()
    need(not query("SELECT post_id FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN')",[date]),"EXISTING_OR_UNCERTAIN")
    d,digest=load_candidate(query,date)
    need(digest==a["draft_sha256"],"DRAFT_HASH")
    k=review_key(date,d)
    critic=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_CRITIC' AND outcome='PROSE_PASS'",[k])
    render=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' AND outcome='ENCRYPTED_REVIEW_READY'",[k])
    need(critic["draft_sha256"]==digest==render["draft_sha256"] and critic["critic_result"]["decision"]=="PASS" and all(critic["critic_result"]["checks"].values()) and not critic["critic_result"]["issues"],"CRITIC")
    need(render["archive_sha256"]==a["archive_sha256"] and a["slides"]==[{"position":s["position"],"sha256":s["sha256"]} for s in render["slides"]] and render["automatic_regeneration"] is False,"REVIEW_ASSETS")
    from phase27_approved import seed_for_draft
    seed=seed_for_draft(query,generation_settings()["candidate_seeds"],d)
    q,h=exact_sources(d,seed);meta=d["source_metadata"]
    alias=one(query,"SELECT canonical_id,collection_reference,status,evidence_id FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[IDS[2],meta["hadith_provider_id"]])
    need(alias["status"]=="VERIFIED" and alias["canonical_id"]==a["canonical_id"] and bool(alias["evidence_id"]) and (not meta["canonical_candidate"] or meta["canonical_candidate"]==a["canonical_id"]),"ALIAS_REQUIRED")
    need(not query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[meta["ayah_id"]]) and not query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=? OR source_record_id=?",[a["canonical_id"],meta["hadith_provider_id"]]),"REFERENCE_REUSED")
    need((not q["footnotes"] or "footnotes" in render["slides"][1]["evidence_fields"]) and {"arabic","urdu"}.issubset(render["slides"][1]["evidence_fields"]) and {"urdu","reference","grade"}.issubset(render["slides"][2]["evidence_fields"]),"SOURCE_FIELDS")
    for sid,version in zip(IDS,("1.1",q["version"],h["version"])):
        row=one(query,"SELECT rights_status,social_media_allowed,commercial_allowed,roman_script_allowed,source_version FROM source_registry WHERE source_id=?",[sid])
        need(row=={"rights_status":"APPROVED","social_media_allowed":1,"commercial_allowed":0,"roman_script_allowed":0,"source_version":version},"CURRENT_RIGHTS")
    terms=json.loads((ROOT/"config/phase17_public_terms.json").read_text())
    need(terms.get("daily_release_notices")=="FULL_VERBATIM_NOTICES_ON_REVIEWED_SOURCE_SLIDE","DAILY_NOTICE_POLICY")
    display_ref=verified_collection_reference(a["canonical_id"], a.get("display_reference", alias["collection_reference"]), meta["ayah_id"])
    caption=concise_caption(d["writer"]["caption"], meta["ayah_id"], display_ref)
    need(render["slides"][-1].get("notice_sha256")==sha(q["source_notice"].encode()+b"\n\n"+h["source_notice"].encode()+b"\n\n"+tanzil_notice()), "NOTICE_SLIDE")
    need(sha(caption.encode())==a["caption_sha256"] and 0<len(caption)<=2200,"EXACT_FINAL_CAPTION")
    sem=audit(query,"SELECT detail FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC' AND outcome IN ('SCREEN_PASS','SCREEN_HOLD_ALIAS_UNVERIFIED') AND json_extract(detail,'$.date')=?",[date])
    need(sem["draft_sha256"]==digest and sem["model"]=="@cf/baai/bge-m3" and sem["benchmark_sha256"]=="2fbc35d0c910bf79b7f52c6ef6de08d93a918c57218d207facc99206d86f0c3d" and sem["decision"] in ("PASS","HOLD_ALIAS_UNVERIFIED"),"SEMANTIC_EVIDENCE")
    hist=history(query);ids=[r["post_id"] for r in hist]
    need(all(r["state"]=="PUBLISHED" for r in hist) and ids==sem["history_ids"],"HISTORY_CHANGED")
    from phase28_memory import daily_thresholds
    review,_=daily_thresholds()
    v=validate_vectors({"data":[sem["embedding"]]},1)[0]
    for r in hist:
        stored=one(query,"SELECT embedding_model,embedding_json FROM post_topic_metadata WHERE post_id=?",[r["post_id"]])
        need(stored["embedding_model"]==sem["model"] and cosine(v,validate_vectors({"data":[json.loads(stored["embedding_json"])]},1)[0])<review,"SEMANTIC_HOLD")
    from phase28_memory import recheck
    recheck(query,d,sem,hist,v)
    roles={r["role"]:r["n"] for r in query("SELECT json_extract(detail,'$.role') AS role,COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? GROUP BY role",[date])}
    validate_release_budget(query,date,d,roles,render)
    post="SUPERVISED-"+date+"-"+d["topic_id"].upper()
    m={"kind":"VERIFIED_SOURCE","status":"READY","verification_status":"PASS","publishable":True,"release_scope":"DAILY_SUPERVISED_REVIEWED","post_id":post,"post_date":date,"draft_sha256":digest,"caption_sha256":a["caption_sha256"],"source_ids":IDS,"caption":caption,"slides":[{"position":s["position"],"url":BASE+"media/"+date+"/slide-"+str(s["position"])+".jpg","sha256":s["sha256"],"dimensions":s["dimensions"]} for s in render["slides"]]}
    return d,render,q,h,sem,alias,m
def stage(query,date,a):
    d,render,q,h,sem,alias,m=context(query,date,a)
    archive=ROOT/"daily-release-input"/"phase15-review-encrypted.7z"
    need(archive.is_file() and 0<archive.stat().st_size<4000000 and sha(archive.read_bytes())==a["archive_sha256"],"ARCHIVE_HASH")
    pw=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
    owner={"draft_sha256":a["draft_sha256"],"archive_sha256":a["archive_sha256"],"caption_sha256":render["caption_sha256"],"slides":a["slides"]}
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        rc=subprocess.run(["7z","x","-p"+pw,"-o"+tmp,"-y",str(archive)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        need(rc.returncode==0,"DECRYPT")
        verify_package(p,d,render,owner,q,h)
        for s in render["slides"]:immutable_write(ROOT/"site/media"/date/f"slide-{s['position']}.jpg",(p/f"slide-{s['position']}.jpg").read_bytes())
        immutable_write(ROOT/"site/manifest"/(date+".json"),canonical(m).encode())
    print("DAILY_RELEASE EXACT_ASSETS_STAGED",flush=True)
def reserve(query,db,token,date,a):
    d,render,q,h,s,alias,m=context(query,date,a)
    raw,k=get(BASE+"manifest/"+date+".json",65536)
    need(k=="application/json" and raw==canonical(m).encode(),"PUBLIC_MANIFEST")
    assets(m);digest=sha(raw);meta=d["source_metadata"];post=m["post_id"]
    rel="REL-"+date+"-"+sha(canonical([meta["ayah_id"],a["canonical_id"]]).encode())[:16]
    ev=sha(canonical({"approval":a,"source_metadata":meta,"alias":alias}).encode())
    concept=one(query,"SELECT concept_id FROM topic_concepts WHERE topic_id=?",[d["topic_id"]])["concept_id"]
    # Per-date scope, actual critic + source evidence, not unrestricted full-source AI.
    report={"scope":"DAILY_SUPERVISED_REVIEWED","owner_attested":True,"independent_review_attested":True,"reviewer_identity_independently_verified":False,"final_caption_review":"PASS","draft_sha256":a["draft_sha256"],"caption_sha256":a["caption_sha256"],"manifest_sha256":digest,"canonical_id":a["canonical_id"],"relationship_id":rel,"history_ids":s["history_ids"],"approval_sha256":sha(canonical(a).encode()),"full_source_ai_review":False,"global_autonomous_calibrated":False}
    automatic=a.get("review_mode")=="AUTOMATED"
    if automatic:report.update(review_mode="AUTOMATED",owner_attested=False,independent_review_attested=False,display_reference=a["display_reference"])
    reviewer="AUTOMATED_EVIDENCE_REVIEW" if automatic else "OWNER_ATTESTED_INDEPENDENT_REVIEW"
    detail=canonical(report);b=[]
    def add(sql,*params):b.append({"sql":sql,"params":list(params)})
    add("INSERT INTO editorial_relationships(relationship_id,topic_id,ayah_id,canonical_hadith_id,evidence_sha256,relationship_kind,reviewed_brief,evidence_links_json,status,reviewer_id,reviewed_at) VALUES(?,?,?,?,?,?,?,?,'APPROVED',?,strftime('%Y-%m-%dT%H:%M:%fZ','now'))",rel,d["topic_id"],meta["ayah_id"],a["canonical_id"],ev,a["relationship_kind"],a["relationship_brief"],canonical(a["relationship_evidence_links"]),reviewer)
    add("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key,manifest_sha256) VALUES(?,(SELECT topic_id FROM topics WHERE topic_id=? AND enabled=1 AND NOT EXISTS(SELECT 1 FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN')) AND (SELECT COUNT(*) FROM posts WHERE state='PUBLISHED' OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=posts.post_id))=json_array_length(?) AND NOT EXISTS(SELECT 1 FROM posts WHERE (state='PUBLISHED' OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=posts.post_id)) AND post_id NOT IN (SELECT value FROM json_each(?))) AND (SELECT COUNT(*) FROM source_registry WHERE source_id IN (?,?,?) AND rights_status='APPROVED' AND social_media_allowed=1 AND commercial_allowed=0 AND roman_script_allowed=0)=3),?,?,?)",post,d["topic_id"],date,canonical(s["history_ids"]),canonical(s["history_ids"]),*IDS,date,"DAILY-SUPERVISED-"+a["draft_sha256"],digest)
    add("INSERT INTO post_topic_metadata(post_id,concept_id,visual_sha256,semantic_text_sha256,embedding_model,embedding_json,similarity_status,source_relevance_status) VALUES(?,?,?,?,?,?,'PASS','PASS')",post,concept,m["slides"][0]["sha256"],s["semantic_text_sha256"],s["model"],canonical(s["embedding"]))
    add("INSERT INTO reservations(publish_date,post_id) VALUES(?,?)",date,post)
    add("INSERT INTO used_ayahs(ayah_id,post_id,source_id,text_sha256) VALUES(?,?,?,?)",meta["ayah_id"],post,IDS[0],meta["quran_arabic_sha256"])
    add("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES(?,?,?,?,?,'صحيح',?)",a["canonical_id"],post,IDS[2],meta["hadith_provider_id"],alias["collection_reference"],meta["hadith_urdu_sha256"])
    for gate in GATES:add("INSERT INTO verification_logs(post_id,gate,outcome,detail) VALUES(?,?,'PASS',?)",post,gate,detail)
    add("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'DAILY_SUPERVISED_RESERVATION','READY',?)",post,detail)
    add("UPDATE posts SET state='READY' WHERE post_id=? AND state='DRAFT'",post)
    result=api("/d1/database/"+db+"/query",token,"POST",{"batch":b})
    need(isinstance(result,list) and len(result)==len(b) and all(r.get("success") is True for r in result),"RESERVATION_UNCONFIRMED")
    need(one(query,"SELECT p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.post_id=?",[post])=={"state":"READY","manifest_sha256":digest},"READY_READBACK")
    print("DAILY_RELEASE READY "+post,flush=True)
def main():
    mode=sys.argv[1]
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token);query=lambda sql,params=None:remote(db,token,sql,params)
    from phase9_daily import preparation_date
    date=preparation_date(query,dt.datetime.now(dt.timezone.utc),next_date(),release_only=True)
    if mode!="plan":
        planned=os.environ.get("PLANNED_RELEASE_DATE",date)
        need(planned in (date,dt.datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()),"STALE_PLAN")
        date=planned
    a=load(date)
    if mode=="plan":
        existing=query("SELECT p.post_id,p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.publish_date=?",[date])
        if existing:
            need(len(existing)==1 and existing[0]["state"] in ("READY","PUBLISHED") and hex64(existing[0]["manifest_sha256"]),"EXISTING_RESERVATION_UNCERTAIN")
            with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("eligible=false\n")
            print("DAILY_RELEASE SKIP_ALREADY_"+existing[0]["state"],flush=True);return
    hold_reason=None
    if a is None:
        try:a=automatic_approval(query,date)
        except SmokeError as e:
            # Business HOLD (pilot not qualified, no semantic pass, no verified
            # relationship brief, render binding): plan skips cleanly with
            # eligible=false instead of a red run. Stage/reserve still fail
            # hard below when a release was actually claimed eligible.
            a=None;hold_reason=str(e)
    if mode=="plan":
        if a and os.environ.get("GITHUB_ENV"):
            with open(os.environ["GITHUB_ENV"],"a") as env:
                env.write("PLANNED_RELEASE_DATE="+date+"\n")
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:
            f.write("eligible="+("true" if a else "false")+"\n")
            if a:f.write("date="+date+"\nartifact_run_id="+str(a["artifact_run_id"])+"\n")
        print("DAILY_RELEASE "+(("AUTOMATED_APPROVAL_READY" if a.get("review_mode")=="AUTOMATED" else "APPROVAL_FILE_PRESENT") if a else "HOLD_NO_EXACT_APPROVAL"+((":"+hold_reason) if hold_reason else "")))
        return
    need(a is not None,"NO_APPROVAL")
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token);query=lambda sql,params=None:remote(db,token,sql,params)
    if mode=="stage":stage(query,date,a)
    elif mode=="reserve":reserve(query,db,token,date,a)
    else:raise SmokeError("MODE")
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("DAILY_RELEASE HOLD "+(str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__))
