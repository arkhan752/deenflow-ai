"""Scoped first supervised release; no general automation or new inference.
Uses owner-attested exact review + deterministic source checks + prose critic
and empty history baseline. Never claims full-source AI or calibrated similarity.
"""
import datetime as dt,json,os,sys,tempfile,subprocess,shutil,hmac,hashlib,math
from pathlib import Path
from zoneinfo import ZoneInfo
from phase10_prepare_release import verify,require
from phase10_release_preflight import tanzil_notice
from phase9_review_bundle import validate_password
from phase9_daily import ROOT,canonical,sha,get,expected
from phase3_cloudflare import secret,api,SmokeError
from phase6_seed_d1 import find_db,remote,objects,SQL_OBJECTS
from phase9_archive import immutable_write
from verbatim_source import quran,hadith
import content_engine as ce
BASE="https://arkhan752.github.io/deenflow-ai/"
CFG=json.loads((ROOT/"config/first_live_release.json").read_text())
DATE=CFG["target_date"];POST=CFG["post_id"];STAGE=CFG["stage_sha256"]
KEY="FIRST-SUPERVISED-"+STAGE
def one(query,sql,args=None):
    r=query(sql,args);require(len(r)==1,"EXPECTED_SINGLE_ROW");return r[0]
def audit(query,key,stage,outcome,expected_hash=None):
    r=one(query,"SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,stage])
    require(r["outcome"]==outcome and (expected_hash is None or sha(r["detail"].encode())==expected_hash),"RELEASE_AUDIT_MISMATCH")
    return json.loads(r["detail"])
def context(query):
    require(CFG["enabled"] is True and CFG["scope"]=="EXACT_FIRST_SUPERVISED_RELEASE_ONLY" and CFG["autonomous_enabled"] is False and CFG["paid_fallback"] is False and DATE=="2026-12-05","FIRST_SCOPE")
    require(objects(query(SQL_OBJECTS))==expected(),"SCHEMA_CHANGED")
    approval=json.loads((ROOT/"config/first_release_owner_review.json").read_text())
    draft=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
    stage=audit(query,"FIRST-RELEASE-STAGED-"+STAGE,"FIRST_RELEASE_STAGE","STAGED_PRIVATE",STAGE)
    require(stage["approval_sha256"]==ce.digest(approval) and stage["draft_sha256"]==ce.digest(draft) and approval["source_reuse_compliance"]=="VERIFIED_AS_ATTESTED_BY_OWNER" and approval["independent_qualified_review"]=="COMPLETED_AS_ATTESTED_BY_OWNER" and approval["owner_requested_instagram_launch"] is True,"APPROVAL_CHANGED")
    reg=audit(query,"FIRST-RELEASE-REGISTRY-"+STAGE,"FIRST_RELEASE_REGISTRY","SCOPED_REGISTERED")
    require(reg["stage_sha256"]==STAGE and reg["source_ids"]==CFG["source_ids"][1:] and reg["canonical_hadith_id"]=="muslim:2999","REGISTRY_CHANGED")
    editorial=audit(query,"FIRST-RELEASE-EDITORIAL-"+STAGE,"FIRST_RELEASE_EDITORIAL_RESULT","PROSE_PASS",CFG["editorial_report_sha256"])
    require(editorial["scope"]=="ORIGINAL_PROSE_ONLY" and editorial["semantic_status"]=="EMPTY_HISTORY_BASELINE" and editorial["history_count"]==0 and editorial["critic_result"]["decision"]=="PASS" and all(editorial["critic_result"]["checks"].values()) and not editorial["critic_result"]["issues"],"EDITORIAL_SCOPE")
    vec=editorial["embedding"]
    require(len(vec)==1024 and all(type(v) in (float,int) and math.isfinite(v) for v in vec) and any(vec),"EMBEDDING")
    for i,s in enumerate(CFG["source_ids"]):
        row=one(query,"SELECT rights_status,social_media_allowed,commercial_allowed,roman_script_allowed,source_version,evidence_id FROM source_registry WHERE source_id=?",[s])
        require(row["rights_status"]=="APPROVED" and row["social_media_allowed"]==1 and row["commercial_allowed"]==0 and row["roman_script_allowed"]==0 and row["source_version"]==["1.1","1.1.3","v1.36.0"][i] and (i==0 or row["evidence_id"]=="FIRST-RELEASE-STAGED-"+STAGE),"SOURCE_RIGHTS")
    alias=one(query,"SELECT canonical_id,collection_reference,status FROM hadith_alias_registry WHERE source_id=? AND source_record_id='3298'",[CFG["source_ids"][2]])
    require(alias=={"canonical_id":"muslim:2999","collection_reference":"Sahih Muslim 2999","status":"VERIFIED"},"ALIAS")
    q,h=quran(2,153),hadith("3298")
    hashes={"quran_arabic":q["arabic_sha256"],"quran_urdu":q["urdu_sha256"],"quran_notice":sha(q["source_notice"].encode()),"hadith_urdu":h["urdu_sha256"],"hadith_notice":sha(h["source_notice"].encode())}
    require(hashes==stage["source_hashes"] and h["grade"]=="صحيح","SOURCE_CHANGED")
    return approval,draft,stage,editorial,q,h
def manifest(stage,caption):
    require(sha(caption.encode())==stage["caption_sha256"] and len(caption)<=2200,"CAPTION")
    return {"kind":"VERIFIED_SOURCE","status":"READY","verification_status":"PASS","publishable":True,"release_scope":"FIRST_SUPERVISED_ONLY","post_id":POST,"post_date":DATE,"stage_sha256":STAGE,"source_ids":CFG["source_ids"],"caption":caption,"slides":[{"position":s["position"],"url":BASE+"media/"+DATE+"/slide-"+str(s["position"])+".jpg","sha256":s["sha256"],"dimensions":[1080,1350]} for s in stage["slides"]]}
def stage_site(query):
    a,d,s,e,q,h=context(query)
    require(one(query,"SELECT COUNT(*) AS n FROM posts")["n"]==0,"HISTORY_NOT_EMPTY")
    archive=ROOT/"release_input"/"first-release-staged.7z"
    require(archive.is_file() and archive.stat().st_size<=4000000,"ARCHIVE")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);pw=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
        rc=subprocess.run(["7z","x","-p"+pw,"-o"+tmp,"-y",str(archive)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        require(rc.returncode==0 and (p/"staged-manifest.json").read_bytes()==canonical(s).encode(),"STAGE_ARCHIVE")
        (p/"staged-manifest.json").unlink()
        require(verify(p,a,q,h,d)==s,"EXACT_RELEASE")
        m=manifest(s,(p/"caption.txt").read_bytes().decode("utf-8"))
        for i in range(1,6):immutable_write(ROOT/"site/media"/DATE/f"slide-{i}.jpg",(p/f"slide-{i}.jpg").read_bytes())
        immutable_write(ROOT/"site/manifest"/(DATE+".json"),canonical(m).encode())
    print("FIRST_PUBLIC_MEDIA_PREPARED: exact approved files only",flush=True)
def public(query):
    a,d,s,e,q,h=context(query)
    raw,kind=get(BASE+"manifest/"+DATE+".json",65536)
    m=json.loads(raw);require(raw==canonical(manifest(s,m["caption"])).encode(),"PUBLIC_MANIFEST_MISMATCH")
    require(all(n in m["caption"] for n in (q["source_notice"],h["source_notice"],tanzil_notice().decode(),q["attribution"],"HadeethEnc.com")),"PUBLIC_NOTICE")
    for item in m["slides"]:
        b,k=get(item["url"],512000)
        require(k=="image/jpeg" and sha(b)==item["sha256"],"PUBLIC_IMAGE_HASH")
    return sha(raw),m,s,e
def reserve(query,db,token):
    digest,m,s,e=public(query)
    print("FIRST_PUBLIC_HTTPS_PASS "+digest,flush=True)
    previous=query("SELECT post_id,state,manifest_sha256 FROM posts WHERE post_id=?",[POST])
    if previous:
        require(previous==[{"post_id":POST,"state":"READY","manifest_sha256":digest}],"EXISTING_POST_CONFLICT")
        return
    concept=one(query,"SELECT c.concept_id FROM topic_concepts c JOIN topics t ON t.topic_id=c.topic_id WHERE t.topic_id='ibadat-06' AND t.enabled=1")["concept_id"]
    detail=canonical({"stage_sha256":STAGE,"manifest_sha256":digest,"review_basis":CFG["approval_basis"],"mode":"SUPERVISED","publish_date":DATE,"semantic_status":"EMPTY_HISTORY_BASELINE","full_source_ai_review":False,"full_post_semantic_calibrated":False})
    # D1 REST batch is transactional; all statements parameterized. First-only
    # exception uses existing scoped audit, not a fictitious CRITIC_PASS row.
    b=[]
    def add(sql,*params):b.append({"sql":sql,"params":list(params)})
    add("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key,manifest_sha256) VALUES(?,(SELECT topic_id FROM topics WHERE topic_id='ibadat-06' AND enabled=1 AND NOT EXISTS(SELECT 1 FROM posts) AND (SELECT COUNT(*) FROM source_registry WHERE source_id IN (?,?,?) AND rights_status='APPROVED' AND social_media_allowed=1 AND commercial_allowed=0)=3),?,?,?)",POST,*CFG["source_ids"],DATE,KEY,digest)
    add("INSERT INTO post_topic_metadata(post_id,concept_id,visual_sha256,semantic_text_sha256,embedding_model,embedding_json,similarity_status,source_relevance_status) VALUES(?,?,?,?,?,?,'PASS','PASS')",POST,concept,s["slides"][0]["sha256"],e["semantic_text_sha256"],e["embedding_model"],canonical(e["embedding"]))
    add("INSERT INTO reservations(publish_date,post_id) VALUES(?,?)",DATE,POST)
    add("INSERT INTO used_ayahs(ayah_id,post_id,source_id,text_sha256) VALUES('2:153',?,?,?)",POST,CFG["source_ids"][0],s["source_hashes"]["quran_arabic"])
    add("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES('muslim:2999',?,?,'3298','Sahih Muslim 2999','صحيح',?)",POST,CFG["source_ids"][2],s["source_hashes"]["hadith_urdu"])
    for gate in ("first_exact_owner_review","first_scoped_terms","first_original_prose_critic","first_empty_history","first_current_source","first_public_https","first_budget_no_inference","first_launch_approval"):
        add("INSERT INTO verification_logs(post_id,gate,outcome,detail) VALUES(?,?,'PASS',?)",POST,gate,detail)
    add("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'FIRST_SUPERVISED_RESERVATION','READY',?)",KEY,detail)
    add("UPDATE posts SET state='READY' WHERE post_id=? AND state='DRAFT'",POST)
    result=api("/d1/database/"+db+"/query",token,"POST",{"batch":b})
    require(isinstance(result,list) and len(result)==len(b) and all(r.get("success") is True for r in result),"RESERVATION_UNCONFIRMED")
    require(one(query,"SELECT p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON p.post_id=r.post_id AND p.publish_date=r.publish_date WHERE p.post_id=?",[POST])=={"state":"READY","manifest_sha256":digest},"RESERVATION_READBACK")
    print("FIRST_SUPERVISED_RESERVATION_PASS "+POST,flush=True)
def issue(query, rehearsal=False):
    now=dt.datetime.now(ZoneInfo("Asia/Kolkata"))
    if rehearsal:require(now.date().isoformat()<DATE,"REHEARSAL_WINDOW")
    else:require(now.date().isoformat()==DATE and now.hour>=8,"RELEASE_WINDOW")
    digest,m,s,e=public(query)
    post=one(query,"SELECT p.post_id,p.state,p.publish_date,p.manifest_sha256 FROM posts p JOIN reservations r ON p.post_id=r.post_id AND p.publish_date=r.publish_date WHERE p.post_id=?",[POST])
    require(post=={"post_id":POST,"state":"READY","publish_date":DATE,"manifest_sha256":digest},"NOT_READY")
    reserve_audit=audit(query,KEY,"FIRST_SUPERVISED_RESERVATION","READY")
    require(reserve_audit["manifest_sha256"]==digest and reserve_audit["stage_sha256"]==STAGE,"RESERVATION_AUDIT")
    require(one(query,"SELECT COUNT(*) AS n FROM posts")["n"]==1,"HISTORY_CHANGED")
    require(one(query,"SELECT COUNT(*) AS n FROM verification_logs WHERE post_id=? AND outcome='PASS' AND gate LIKE 'first_%'",[POST])["n"]==8,"GATES")
    candidate={"kind":"VERIFIED_SOURCE","status":"READY","scope":"FIRST_SUPERVISED_REHEARSAL_ONLY" if rehearsal else "FIRST_SUPERVISED_ONLY","post_id":POST,"publish_date":DATE,"manifest_sha256":digest,"stage_sha256":STAGE,"editorial_report_sha256":CFG["editorial_report_sha256"]}
    key=hmac.new(secret("INTERNAL_APP_SECRET").encode(),b"DEENFLOW_FIRST_SUPERVISED_V1",hashlib.sha256).hexdigest()
    issued=int(now.timestamp()*1000);expires=issued+900000
    pd=sha(canonical(candidate).encode())
    sig=hmac.new(key.encode(),f"DEENFLOW_READY_V1\n{pd}\n{issued}\n{expires}".encode(),hashlib.sha256).hexdigest()
    receipt={"version":1,"purpose":"DEENFLOW_READY","payload_sha256":pd,"issued_at":issued,"expires_at":expires,"signature":sig}
    out=Path(os.environ["RUNNER_TEMP"])/("first-rehearsal-receipt.json" if rehearsal else "first-ready-receipt.json")
    fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:f.write(canonical({"candidate":candidate,"receipt":receipt}))
    print(("FIRST_REHEARSAL_RECEIPT_ISSUED " if rehearsal else "FIRST_SCOPED_SIGNED_RECEIPT_PASS ")+pd,flush=True)
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    mode=sys.argv[1]
    if mode=="stage":stage_site(query)
    elif mode=="reserve":reserve(query,db,token)
    elif mode=="issue":issue(query)
    elif mode=="rehearse":issue(query,rehearsal=True)
    else:raise SmokeError("INVALID_MODE")
if __name__=="__main__":
    try:main()
    except SmokeError as e:sys.exit("FIRST_LIVE_HOLD "+(str(e) if str(e).isupper() and len(str(e))<80 else "SANITIZED"))
    except Exception:sys.exit("FIRST_LIVE_HOLD SANITIZED")
