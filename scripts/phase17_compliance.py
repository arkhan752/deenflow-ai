"""Phase 17: verify existing exact review package and public-terms compliance.
No inference, no regeneration, no public media hosting, no READY reservation.
"""
import hashlib,io,json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","editorial","topics","visual"):
    sys.path.insert(0,str(ROOT/folder))
from phase9_daily import canonical,sha,SmokeError
from phase15_review import exact_sources,load_candidate
from phase14_generation import settings as generation_settings
from phase10_release_preflight import tanzil_notice
from phase9_review_bundle import validate_password,encrypt
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
from PIL import Image
import content_engine as ce
DATE="2026-12-06"
KEY="PHASE17-"+DATE
STAGE="PHASE17_PUBLIC_TERMS_PREFLIGHT"
def need(value,code):
    if not value:raise SmokeError(code)
def one(query,sql,params):
    rows=query(sql,params)
    need(len(rows)==1,"AUDIT_NOT_UNIQUE")
    return rows[0]
def full_caption(d,q,h,notice):
    w=ce.validate_writer(d["writer"])
    m=d["source_metadata"]
    refs="Quran "+m["ayah_id"]+" | "+(m["canonical_candidate"] or ("HadeethEnc "+m["hadith_provider_id"]))+" | HadeethEnc "+m["hadith_provider_id"]
    credits=[refs,q["attribution"],"HadeethEnc.com "+h["version"],q["source_notice"],h["source_notice"],notice]
    # Preserve original reviewed prose. If needed remove only optional editorial parts,
    # never source notices. Do not invent new claims or regenerate text.
    choices=[("FULL_FORMAT", [w["title"],w["caption"],"Apni zindagi mein:\n"+"\n".join("- "+x for x in w["actions"]),w["cta"],*credits," ".join(w["hashtags"])]),
             ("COMPACT_FORMAT",[w["title"],w["caption"],*credits," ".join(w["hashtags"])]),
             ("COMPACT_NO_TAGS",[w["title"],w["caption"],*credits]),
             ("MESSAGE_AND_CREDITS",[w["caption"],*credits])]
    for style,parts in choices:
        caption="\n\n".join(parts)
        if len(caption)<=2200 and all(x in caption for x in credits):return caption,style
    raise SmokeError("FULL_NOTICE_CAPTION_LIMIT")
def verify_package(folder,d,render,owner,q,h):
    count = len(render["slides"])
    need(count in (5, 6), "SLIDE_COUNT")
    expected={"caption-preview.txt","source-notices.txt","review.json",*[f"slide-{i}.jpg" for i in range(1,count+1)]}
    need({p.name for p in folder.iterdir()}==expected and all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),"ARCHIVE_FILE_SET")
    m=json.loads((folder/"review.json").read_text())
    need(m=={k:v for k,v in render.items() if k not in ("archive_sha256","scope")},"ARCHIVE_MANIFEST")
    need(owner["draft_sha256"]==render["draft_sha256"] and owner["archive_sha256"]==render["archive_sha256"] and owner["caption_sha256"]==render["caption_sha256"],"OWNER_HASH")
    need(owner["slides"]==[{"position":s["position"],"sha256":s["sha256"]} for s in render["slides"]],"OWNER_SLIDES")
    need([s["position"] for s in render["slides"]]==list(range(1,count+1)),"SLIDE_ORDER")
    for s in render["slides"]:
        raw=(folder/f"slide-{s['position']}.jpg").read_bytes()
        need(sha(raw)==s["sha256"] and len(raw)==s["bytes"] and 0<len(raw)<=512000,"SLIDE_HASH")
        with Image.open(io.BytesIO(raw)) as im:
            need(im.format=="JPEG" and im.size==(1080,1350),"SLIDE_FORMAT");im.load()
    preview=(folder/"caption-preview.txt").read_bytes()
    need(preview==d["caption_preview"].encode() and sha(preview)==render["caption_sha256"],"CAPTION_HASH")
    notices=q["source_notice"].encode()+b"\n\n"+h["source_notice"].encode()+b"\n\n"+tanzil_notice()
    if count == 6:
        need(render["slides"][-1].get("notice_sha256") == sha(notices) and
             render.get("source_notice_placement") == "IN_CAROUSEL", "NOTICE_SLIDE")
    need((folder/"source-notices.txt").read_bytes()==notices and sha(notices)==render["notice_sha256"],"NOTICE_HASH")
def main():
    terms=json.loads((ROOT/"config/phase17_public_terms.json").read_text())
    need(terms["basis"]=="PUBLIC_CONDITIONAL_REPUBLICATION_TERMS" and terms["commercial"] is False and terms["roman_transliteration"] is False and terms["notices"]=="FULL_VERBATIM_NOTICES_IN_SAME_POST_CAPTION","TERMS_SCOPE")
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    d,digest=load_candidate(query,DATE)
    render=json.loads(one(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' AND outcome='ENCRYPTED_REVIEW_READY'",["PHASE15-"+DATE])["detail"])
    owner=json.loads(one(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE16_OWNER_REVIEW' AND outcome='OWNER_ATTESTED'",["PHASE15-"+DATE])["detail"])
    semantic=json.loads(one(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE16_SEMANTIC' AND outcome='SCREENING_COMPLETE'",["PHASE16-"+DATE])["detail"])
    need(render["draft_sha256"]==digest==semantic["draft_sha256"] and semantic["current_candidate_screen"]=="PASS","CANDIDATE_SCREEN")
    need(semantic["calibration"]["similar_misses"]==0 and semantic["max_similarity"]<semantic["calibration"]["review_threshold"],"SEMANTIC_SCOPE")
    seed=generation_settings()["candidate_seeds"].get(d["topic_id"]);q,h=exact_sources(d,seed)
    pw=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
    archive=ROOT/"phase17-input"/"phase15-review-encrypted.7z"
    need(archive.is_file() and 0<archive.stat().st_size<4000000 and sha(archive.read_bytes())==render["archive_sha256"],"ARCHIVE_HASH")
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        result=subprocess.run(["7z","x","-p"+pw,"-o"+str(folder),"-y",str(archive)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        need(result.returncode==0,"DECRYPT")
        verify_package(folder,d,render,owner,q,h)
        caption,style=full_caption(d,q,h,tanzil_notice().decode("utf-8"))
        (folder/"caption-final.txt").write_bytes(caption.encode())
        report={"date":DATE,"draft_sha256":digest,"archive_sha256":render["archive_sha256"],"slides":render["slides"],"caption_sha256":sha(caption.encode()),"caption_chars":len(caption),"caption_style":style,"source_notices":"PASS_FULL_IN_CAPTION","terms_basis":terms["id"],"source_metadata":d["source_metadata"],"owner_review":"ATTESTED_EXISTING_ASSETS","final_caption_review":"REQUIRED","semantic_candidate":"PASS","global_semantic_calibrated":False,"publishable":False,"production_receipt":"PENDING"}
        (folder/"release-preflight.json").write_text(canonical(report),encoding="utf-8")
        dest=ROOT/"phase17-compliance-encrypted.7z"
        encrypt(folder,dest,pw);report["compliance_archive_sha256"]=sha(dest.read_bytes())
    # Public terms are license evidence, not a written provider reply. Update only
    # pinned general rows still PENDING; revocations and conflicting versions HOLD.
    sources=[("quranenc-urdu-junagarhi-1.1.3",q["version"],"QuranEnc.com; supervised by Rowwad Translation Center","https://quranenc.com/en/home",q["export_sha256"]),
             ("hadeethenc-urdu-v1.36.0",h["version"],"HadeethEnc.com","https://hadeethenc.com/en",h["export_sha256"])]
    for sid,version,publisher,url,export in sources:
        row=one(query,"SELECT rights_status,source_version,evidence_id FROM source_registry WHERE source_id=?",[sid])
        need(row["source_version"]==version and (row["rights_status"]=="PENDING" or row["rights_status"]=="APPROVED" and row["evidence_id"]==terms["id"]),"GENERAL_RIGHTS_CONFLICT")
    for sid,version,publisher,url,export in sources:
        query("UPDATE source_registry SET rights_status='APPROVED',roman_script_allowed=0,social_media_allowed=1,commercial_allowed=0,publisher=?,terms_url=?,license_name=?,payload_sha256=?,evidence_id=?,reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE source_id=? AND source_version=? AND rights_status='PENDING'",[publisher,url,"Public conditional verbatim noncommercial republication; full in-post notices and current edition required",export,terms["id"],sid,version])
        row=one(query,"SELECT rights_status,social_media_allowed,roman_script_allowed,commercial_allowed,evidence_id FROM source_registry WHERE source_id=?",[sid])
        need(row=={"rights_status":"APPROVED","social_media_allowed":1,"roman_script_allowed":0,"commercial_allowed":0,"evidence_id":terms["id"]},"GENERAL_RIGHTS_READBACK")
    report["general_source_rights"]="PASS_CONDITIONAL_SCOPE"
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'COMPLIANCE_READY_PRIVATE',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[KEY,STAGE,canonical(report),KEY,STAGE])
    print("PHASE17 COMPLIANCE_READY_PRIVATE",flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE17 HOLD "+(str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__))
