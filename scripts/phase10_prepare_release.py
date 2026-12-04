"""Stage exact owner-approved release privately; no public assets or READY reservation.
Records an immutable content-addressed audit in D1. No AI calls.
"""
import datetime as dt,json,os,subprocess,sys,tempfile
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image
from phase10_release_preflight import require,sha,tanzil_notice
from phase9_review_bundle import validate_password,encrypt
from phase9_daily import ROOT,canonical
from phase3_cloudflare import secret,SmokeError
from phase6_seed_d1 import find_db,remote
from verbatim_source import quran,hadith
import content_engine as ce
def verify(folder,approval,q,h,draft):
    p=Path(folder);a=approval["final_artifact"]
    require(approval["owner_requested_instagram_launch"] is True and approval["independent_qualified_review"]=="COMPLETED_AS_ATTESTED_BY_OWNER" and approval["source_reuse_compliance"]=="VERIFIED_AS_ATTESTED_BY_OWNER","OWNER_ATTESTATION")
    require(a["artifact_id"]==15829989663 and a["review_status"]=="APPROVED_BY_OWNER_STATEMENT","APPROVED_ARTIFACT")
    expected={"caption.txt","original-caption.txt","review.json","review-instructions.md",*[f"slide-{i}.jpg" for i in range(1,6)]}
    require({x.name for x in p.iterdir()}==expected and all(x.is_file() and not x.is_symlink() for x in p.iterdir()),"RELEASE_FILES")
    m=json.loads((p/"review.json").read_text())
    require(m["scope"]=="PRIVATE_REVIEW_ONLY" and m["publishable"] is False and m["design_profile"]=="premium_emerald_gold_v1" and m["review_draft_sha256"]==ce.digest(draft),"RELEASE_DRAFT")
    sources={"quran_arabic":q["arabic_sha256"],"quran_urdu":q["urdu_sha256"],"quran_notice":sha(q["source_notice"].encode()),"hadith_urdu":h["urdu_sha256"],"hadith_notice":sha(h["source_notice"].encode())}
    require(m["source_hashes"]==sources and q["id"]=="2:153" and h["id"]=="3298" and h["grade"]=="صحيح","RELEASE_SOURCE")
    caption=(p/"caption.txt").read_bytes()
    require(sha(caption)==a["caption_sha256"]==m["caption_sha256"] and len(caption.decode())<=2200,"APPROVED_CAPTION")
    require(all(x in caption for x in (q["source_notice"].encode(),h["source_notice"].encode(),tanzil_notice(),q["attribution"].encode(),b"HadeethEnc.com")),"SOURCE_NOTICES")
    require([x["position"] for x in m["slides"]]==[1,2,3,4,5] and len(a["image_sha256"])==5,"SLIDE_ORDER")
    for i,s in enumerate(m["slides"],1):
        file=p/f"slide-{i}.jpg";raw=file.read_bytes()
        require(0<len(raw)<=512000 and len(raw)==s["bytes"] and sha(raw)==s["sha256"]==a["image_sha256"][i-1],"APPROVED_IMAGE")
        with Image.open(file) as im:
            require(im.size==(1080,1350) and im.format=="JPEG","IMAGE_DIMENSIONS")
            im.verify()
        with Image.open(file) as im:im.load()
    require(set(m["slides"][1]["evidence_fields"])>={"arabic","urdu","footnotes"} and set(m["slides"][2]["evidence_fields"])>={"urdu","reference","grade"},"EVIDENCE_FIELDS")
    return {"schema_version":1,"kind":"VERIFIED_SOURCE","status":"STAGED_PRIVATE","publishable":False,"topic_id":"ibadat-06","quran_id":q["id"],"hadith_id":h["id"],"hadith_reference":"Sahih Muslim 2999","source_hashes":sources,"source_versions":{"tanzil":"1.1","quranenc":q["version"],"hadeethenc":h["version"]},"approval_sha256":ce.digest(approval),"draft_sha256":m["review_draft_sha256"],"caption_sha256":sha(caption),"slides":[{"position":s["position"],"sha256":s["sha256"],"dimensions":[1080,1350],"bytes":s["bytes"]} for s in m["slides"]],"gates":{"exact_assets":"PASS","source_integrity":"PASS","source_notices":"PASS","owner_visual":"ATTESTED","religious_review":"OWNER_ATTESTED","source_terms":"OWNER_ATTESTED","editorial_critic":"HOLD","semantic":"HOLD","public_https":"HOLD","reservation":"HOLD"}}
def record(query,manifest):
    encoded=canonical(manifest);digest=sha(encoded.encode());key="FIRST-RELEASE-STAGED-"+digest
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'FIRST_RELEASE_STAGE','STAGED_PRIVATE',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_STAGE')",[key,encoded,key])
    rows=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_STAGE'",[key])
    require(rows==[{"outcome":"STAGED_PRIVATE","detail":encoded}],"STAGE_AUDIT_MISMATCH")
    return digest
def main():
    pw=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
    archive=ROOT/"release_input"/"release-review-encrypted.7z"
    require(archive.is_file() and archive.stat().st_size<4000000,"ARCHIVE_MISSING")
    approval=json.loads((ROOT/"config/first_release_owner_review.json").read_text())
    draft=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token);query=lambda sql,params=None:remote(db,token,sql,params)
    with tempfile.TemporaryDirectory() as tmp:
        rc=subprocess.run(["7z","x","-p"+pw,"-o"+tmp,"-y",str(archive)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        require(rc.returncode==0,"DECRYPT")
        manifest=verify(tmp,approval,quran(2,153),hadith("3298"),draft)
        print("FIRST_RELEASE_EXACT_ASSETS_PASS",flush=True)
        sources=query("SELECT source_id,provider,source_version,rights_status,social_media_allowed FROM source_registry ORDER BY source_id")
        aliases=query("SELECT source_id,source_record_id,canonical_id,collection_reference,status FROM hadith_alias_registry WHERE source_record_id=?",["3298"])
        print("FIRST_RELEASE_REGISTRY "+canonical({"sources":sources,"aliases":aliases}),flush=True)
        digest=record(query,manifest)
        (Path(tmp)/"staged-manifest.json").write_text(canonical(manifest),encoding="utf-8")
        encrypt(tmp,ROOT/"first-release-staged.7z",pw)
        print("FIRST_RELEASE_STAGED_PASS "+canonical({"sha256":digest,"slides":5,"state":"STAGED_PRIVATE","publishable":False}),flush=True)
if __name__=="__main__":
    try:main()
    except SmokeError as e:
        code=str(e)
        sys.exit("FIRST_RELEASE_STAGE_HOLD "+(code if code.isupper() and len(code)<64 else "SANITIZED"))
    except Exception:sys.exit("FIRST_RELEASE_STAGE_HOLD SANITIZED")
