"""Prepare exactly the owner-attested second supervised release, not blanket approval.
No Meta mutations. The separate upload switch stays OFF. All actual source and asset
checks are repeated. Reservation is transactional; no regeneration or retry on ambiguity.
"""
import datetime as dt,hashlib,hmac,io,json,math,os,sys
from pathlib import Path
from zoneinfo import ZoneInfo
from phase19_host import ROOT,BASE,DATE,IDS,context,need,one,audit,manifest as review_manifest
from phase9_daily import canonical,sha,get
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret,api,SmokeError
from phase6_registry_plan import history
from phase16_semantic import validate_vectors
from topic_engine import cosine
from PIL import Image
C=json.loads((ROOT/"config/phase20_reservation.json").read_text())
POST=C["post_id"];KEY="SUPERVISED-RESERVATION-"+C["draft_sha256"]
GATES=("source_notices","source_rights","relationship","editorial","semantic","render","visual_review","https","budget","launch_approval")
def policy():
    p=json.loads((ROOT/"config/publisher_config.json").read_text())
    need(C["scope"]=="EXACT_SUPERVISED_RELEASE_ONLY" and C["date"]==DATE and C["owner_release_authorized_for_reservation"] is True and C["live_upload_enabled"] is False and C["automatic_regeneration"] is False and C["religious_review"]=="COMPLETED_AS_ATTESTED_BY_OWNER" and p["mode"]=="DRY_RUN" and p["publishing_enabled"] is False and p["live_transport_enabled"] is False,"UPLOAD_MUST_STAY_OFF")
def production_manifest(review):
    return {**review,"kind":"VERIFIED_SOURCE","status":"READY","verification_status":"PASS","publishable":True,"release_scope":C["scope"],"post_id":POST}
def assets(m,reader=get):
    for item in m["slides"]:
        b,k=reader(item["url"],512000)
        need(k=="image/jpeg" and sha(b)==item["sha256"],"PUBLIC_IMAGE_HASH")
        with Image.open(io.BytesIO(b)) as im:
            need(im.format=="JPEG" and im.size==(1080,1350),"PUBLIC_IMAGE_SIZE");im.load()
def public_manifest(reader=get):
    raw,k=reader(BASE+"manifest/"+DATE+".json",65536)
    local=(ROOT/"site/manifest"/(DATE+".json")).read_bytes()
    need(k=="application/json" and raw==local,"PUBLIC_PRODUCTION_MANIFEST")
    m=json.loads(raw)
    need(raw==canonical(m).encode() and m["post_id"]==POST and m["post_date"]==DATE and m["release_scope"]==C["scope"] and m["draft_sha256"]==C["draft_sha256"] and sha(m["caption"].encode())==C["caption_sha256"],"MANIFEST_SCOPE")
    assets(m,reader)
    return m,sha(raw)
def verify_context(query):
    d,comp,owner,render,semantic,q,h,caption=context(query)
    host=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE19_PUBLIC_HOSTING' AND outcome='HOSTED_VERIFIED'",["PHASE19-"+DATE])
    need(host["public_https"]=="PASS" and host["draft_sha256"]==C["draft_sha256"] and host["caption_sha256"]==C["caption_sha256"] and host["public_manifest_sha256"]==C["public_review_manifest_sha256"],"HOSTED_EVIDENCE")
    need(sha(caption.encode())==C["caption_sha256"] and len(caption)<=2200 and len(caption)>0,"CAPTION_LENGTH_HASH")
    # Exact original editorial message plus full required provider notices.
    need(caption.split("\n\n",1)[0]==d["writer"]["caption"] and all(x in caption for x in (q["source_notice"],h["source_notice"],q["attribution"],"HadeethEnc.com","Quran 4:10","bukhari:2766")),"CAPTION_CONTENT")
    rm=review_manifest(d,comp,caption)
    need(sha(canonical(rm).encode())==C["public_review_manifest_sha256"],"REVIEW_HASH")
    m=production_manifest(rm)
    need((ROOT/"site/manifest"/(DATE+".json")).read_bytes()==canonical(m).encode(),"PRODUCTION_BYTES")
    need(semantic["model"]=="@cf/baai/bge-m3" and semantic["benchmark_sha256"]=="2fbc35d0c910bf79b7f52c6ef6de08d93a918c57218d207facc99206d86f0c3d","SEMANTIC_BENCHMARK")
    hist=history(query)
    need(all(x["state"]=="PUBLISHED" for x in hist) and [x["post_id"] for x in hist]==semantic["history_ids"],"HISTORY_CHANGED")
    vec=validate_vectors({"data":[semantic["embedding"]]},1)[0]
    for row in hist:
        hrow=one(query,"SELECT embedding_model,embedding_json FROM post_topic_metadata WHERE post_id=?",[row["post_id"]])
        need(hrow["embedding_model"]==semantic["model"] and cosine(vec,validate_vectors({"data":[json.loads(hrow["embedding_json"])]},1)[0])<.658876,"SEMANTIC_RECHECK")
    rel=one(query,"SELECT status,evidence_sha256 FROM editorial_relationships WHERE relationship_id=?",[C["relationship_id"]])
    need(rel=={"status":"CANDIDATE","evidence_sha256":C["relationship_evidence_sha256"]},"RELATIONSHIP_REVIEW_SCOPE")
    # No additional inference. Confirm the actual image admission count.
    admissions=query("SELECT json_extract(detail,'$.role') AS role,COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? GROUP BY role",[DATE])
    roles={r["role"]:r["n"] for r in admissions}
    need(roles.get("image")==1 and roles.get("critic")==1 and roles.get("embedding")==2,"BUDGET_LEDGER")
    return d,m,semantic,hist
def reserve(query,db,token):
    policy()
    need(dt.datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()<DATE,"PREPARATION_DATE")
    d,m,s,hist=verify_context(query)
    pub,digest=public_manifest()
    need(pub==m,"MANIFEST_MISMATCH")
    concept=one(query,"SELECT concept_id FROM topic_concepts WHERE topic_id=?",[C["topic_id"]])["concept_id"]
    meta=d["source_metadata"]
    detail=canonical({"scope":C["scope"],"approval":C,"manifest_sha256":digest,"draft_sha256":C["draft_sha256"],"caption_sha256":C["caption_sha256"],"history_ids":s["history_ids"],"full_source_ai_review":False,"global_autonomous_calibrated":False,"religious_review_basis":"OWNER_ATTESTATION_NOT_INDEPENDENTLY_AUTHENTICATED","editorial_review_basis":"LIVE_ORIGINAL_PROSE_CRITIC_PLUS_OWNER_ATTESTED_RELIGIOUS_REVIEW","caption_review_basis":"EXACT_CONTENT_AND_NOTICE_CHECK_BY_DELEGATED_ASSISTANT","budget_basis":"RECORDED_ADMISSIONS_NO_ADDITIONAL_INFERENCE","live_upload_enabled":False})
    b=[]
    def add(sql,*params):b.append({"sql":sql,"params":list(params)})
    add("UPDATE editorial_relationships SET status='APPROVED',reviewer_id='OWNER_ATTESTED_INDEPENDENT_REVIEW',reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE relationship_id=? AND evidence_sha256=? AND status='CANDIDATE'",C["relationship_id"],C["relationship_evidence_sha256"])
    add("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key,manifest_sha256) VALUES(?,(SELECT topic_id FROM topics WHERE topic_id=? AND enabled=1 AND NOT EXISTS(SELECT 1 FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN')) AND (SELECT COUNT(*) FROM posts WHERE state='PUBLISHED' OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=posts.post_id))=json_array_length(?) AND NOT EXISTS(SELECT 1 FROM posts WHERE (state='PUBLISHED' OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=posts.post_id)) AND post_id NOT IN (SELECT value FROM json_each(?))) AND EXISTS(SELECT 1 FROM editorial_relationships WHERE relationship_id=? AND evidence_sha256=? AND status='APPROVED' AND reviewer_id='OWNER_ATTESTED_INDEPENDENT_REVIEW') AND (SELECT COUNT(*) FROM source_registry WHERE source_id IN (?,?,?) AND rights_status='APPROVED' AND social_media_allowed=1 AND commercial_allowed=0 AND roman_script_allowed=0)=3),?,?,?)",POST,C["topic_id"],DATE,canonical(s["history_ids"]),canonical(s["history_ids"]),C["relationship_id"],C["relationship_evidence_sha256"],*IDS,DATE,KEY,digest)
    add("INSERT INTO post_topic_metadata(post_id,concept_id,visual_sha256,semantic_text_sha256,embedding_model,embedding_json,similarity_status,source_relevance_status) VALUES(?,?,?,?,?,?,'PASS','PASS')",POST,concept,m["slides"][0]["sha256"],s["semantic_text_sha256"],s["model"],canonical(s["embedding"]))
    add("INSERT INTO reservations(publish_date,post_id) VALUES(?,?)",DATE,POST)
    add("INSERT INTO used_ayahs(ayah_id,post_id,source_id,text_sha256) VALUES(?,?,?,?)",meta["ayah_id"],POST,IDS[0],meta["quran_arabic_sha256"])
    add("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES(?,?,?,?,?,'صحيح',?)",meta["canonical_candidate"],POST,IDS[2],meta["hadith_provider_id"],"Sahih al-Bukhari 2766",meta["hadith_urdu_sha256"])
    for gate in GATES:add("INSERT INTO verification_logs(post_id,gate,outcome,detail) VALUES(?,?,'PASS',?)",POST,gate,detail)
    add("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE20_SUPERVISED_RESERVATION','READY',?)",KEY,detail)
    add("UPDATE posts SET state='READY' WHERE post_id=? AND state='DRAFT'",POST)
    result=api("/d1/database/"+db+"/query",token,"POST",{"batch":b})
    need(isinstance(result,list) and len(result)==len(b) and all(x.get("success") is True for x in result),"RESERVATION_UNCONFIRMED")
    need(one(query,"SELECT p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.post_id=?",[POST])=={"state":"READY","manifest_sha256":digest},"RESERVATION_READBACK")
    print("PHASE20 SCOPED_READY_RESERVATION_PASS; upload disabled",flush=True)
def rehearse(query):
    policy()
    m,digest=public_manifest()
    p=one(query,"SELECT p.post_id,p.publish_date,p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.post_id=?",[POST])
    need(p=={"post_id":POST,"publish_date":DATE,"state":"READY","manifest_sha256":digest},"NOT_READY")
    a=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE20_SUPERVISED_RESERVATION' AND outcome='READY'",[KEY])
    need(a["manifest_sha256"]==digest and a["approval"]==C,"RESERVATION_AUDIT")
    for gate in GATES:need(one(query,"SELECT outcome FROM verification_logs WHERE post_id=? AND gate=? ORDER BY log_id DESC LIMIT 1",[POST,gate])["outcome"]=="PASS","GATE")
    for sid in IDS:need(one(query,"SELECT rights_status,social_media_allowed,commercial_allowed FROM source_registry WHERE source_id=?",[sid])=={"rights_status":"APPROVED","social_media_allowed":1,"commercial_allowed":0},"RIGHTS")
    candidate={"kind":"VERIFIED_SOURCE","status":"READY","scope":"SUPERVISED_REHEARSAL_ONLY","post_id":POST,"publish_date":DATE,"manifest_sha256":digest,"quran_source_id":IDS[0],"translation_source_id":IDS[1],"hadith":{"source_id":IDS[2]},"gates":dict.fromkeys(GATES,"PASS")}
    key=hmac.new(secret("INTERNAL_APP_SECRET").encode(),b"DEENFLOW_SCOPED_SUPERVISED_V2",hashlib.sha256).hexdigest()
    issued=int(dt.datetime.now(dt.timezone.utc).timestamp()*1000);expires=issued+900000
    pd=sha(canonical(candidate).encode())
    sig=hmac.new(key.encode(),f"DEENFLOW_READY_V1\n{pd}\n{issued}\n{expires}".encode(),hashlib.sha256).hexdigest()
    receipt={"version":1,"purpose":"DEENFLOW_READY","payload_sha256":pd,"issued_at":issued,"expires_at":expires,"signature":sig}
    path=Path(os.environ["RUNNER_TEMP"])/"phase20-rehearsal.json"
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:f.write(canonical({"candidate":candidate,"receipt":receipt}))
    print("PHASE20 REHEARSAL_RECEIPT_CREATED; not publish authorization",flush=True)
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    if sys.argv[1:]==["preflight"]:policy();verify_context(query);print("PHASE20 FINAL_PREFLIGHT_PASS",flush=True)
    elif sys.argv[1:]==["reserve"]:reserve(query,db,token)
    elif sys.argv[1:]==["rehearse"]:rehearse(query)
    else:raise SmokeError("MODE")
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE20 HOLD "+(str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__))
