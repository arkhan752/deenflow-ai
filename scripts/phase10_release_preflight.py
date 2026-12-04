"""Verify exact private premium artifact for a future supervised release.
No production writes, no AI calls, no publish. Owner statement is not an independent review.
"""
import hashlib,json,os,sys,tempfile,subprocess
from pathlib import Path
from PIL import Image
from phase9_review_bundle import validate_password,encrypt
from phase9_private_carousel import make_caption
from verbatim_source import quran,hadith
from phase9_daily import SmokeError,ROOT
import content_engine as ce
def require(ok,code):
    if not ok:raise SmokeError(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def verify_bundle(folder,q,h,draft):
    folder=Path(folder)
    expected={"caption.txt","review.json","review-instructions.md",*[f"slide-{i}.jpg" for i in range(1,6)]}
    require({p.name for p in folder.iterdir()}==expected and all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),"RELEASE_FILE_SET")
    m=json.loads((folder/"review.json").read_text())
    require(m["scope"]=="PRIVATE_REVIEW_ONLY" and m["status"]=="HOLD" and m["publishable"] is False and m["design_profile"]=="premium_emerald_gold_v1" and m["background"]=="FLUX_UNREVIEWED","RELEASE_PRIVATE_SCOPE")
    require(m["review_draft_sha256"]==ce.digest(draft),"RELEASE_DRAFT_CHANGED")
    expected_sources={"quran_arabic":q["arabic_sha256"],"quran_urdu":q["urdu_sha256"],"quran_notice":sha(q["source_notice"].encode()),"hadith_urdu":h["urdu_sha256"],"hadith_notice":sha(h["source_notice"].encode())}
    require(m["source_hashes"]==expected_sources and h["grade"]=="صحيح","RELEASE_SOURCE_CHANGED")
    caption=(folder/"caption.txt").read_bytes()
    require(caption==make_caption(q,h,ce.validate_writer(draft["writer"])).encode() and sha(caption)==m["caption_sha256"] and len(caption.decode())<=2200,"RELEASE_CAPTION_MISMATCH")
    require([x["position"] for x in m["slides"]]==list(range(1,6)),"RELEASE_ORDER")
    for x in m["slides"]:
        p=folder/f"slide-{x['position']}.jpg"
        raw=p.read_bytes()
        require(0<len(raw)<=512000 and len(raw)==x["bytes"] and sha(raw)==x["sha256"],"RELEASE_IMAGE_HASH")
        with Image.open(p) as im:
            require(im.format=="JPEG" and im.size==(1080,1350),"RELEASE_IMAGE_FORMAT")
            im.verify()
        with Image.open(p) as im:im.load()
    require(set(m["slides"][1]["evidence_fields"])>={"arabic","urdu","footnotes"} and set(m["slides"][2]["evidence_fields"])>={"urdu","reference","grade"},"RELEASE_EVIDENCE_FIELDS")
    return {"image_hashes":[x["sha256"] for x in m["slides"]],"caption_hash":m["caption_sha256"],"draft_hash":m["review_draft_sha256"],"source_hashes":expected_sources,"tanzil_notice_present":tanzil_notice() in caption}
def tanzil_notice():
    raw=(ROOT/"data/tanzil/quran-uthmani.txt").read_bytes()
    manifest=json.loads((ROOT/"data/tanzil/manifest.json").read_text())
    require(sha(raw)==manifest["sha256"],"TANZIL_FILE_HASH")
    marker=b"# PLEASE DO NOT REMOVE OR CHANGE THIS COPYRIGHT BLOCK"
    require(raw.count(marker)==1,"TANZIL_NOTICE_MISSING")
    notice=raw[raw.index(marker):]
    require(b"Tanzil Project" in notice and b"tanzil.net" in notice and b"Creative Commons Attribution 3.0" in notice,"TANZIL_NOTICE_INVALID")
    return notice
def prepare_caption(folder,q,h,draft):
    folder=Path(folder);original=(folder/"caption.txt").read_bytes()
    notice=tanzil_notice()
    # All three source notices stay verbatim. Repeated version/URL lines and
    # the full Hadith bibliography already printed on slide 3 need not repeat.
    # Retain the old caption in the private audit package.
    notices=[q["source_notice"],h["source_notice"],notice.decode("utf-8")]
    refs="Surah Al-Baqarah 2:153 | Sahih Muslim 2999 | HadeethEnc 3298"
    core=[refs,q["attribution"],"HadeethEnc.com",*notices]
    options=[[draft["writer"]["caption"],*core," ".join(draft["writer"]["hashtags"])],[draft["writer"]["caption"],*core],core]
    revised=next((x.encode("utf-8") for parts in options if len(x:="\n".join(parts))<=2200),None)
    require(revised is not None,"RELEASE_CAPTION_LIMIT_WITH_NOTICE")
    require(all(n.encode("utf-8") in revised for n in notices),"RELEASE_NOTICE_LOSS")
    (folder/"original-caption.txt").write_bytes(original)
    (folder/"caption.txt").write_bytes(revised)
    meta=json.loads((folder/"review.json").read_text())
    meta["original_caption_sha256"]=sha(original)
    meta["caption_sha256"]=sha(revised)
    meta["caption_chars"]=len(revised.decode())
    meta["tanzil_notice_sha256"]=sha(notice)
    meta["credit_placement"]="FINAL_REVIEW_REQUIRED"
    (folder/"review.json").write_text(json.dumps(meta,ensure_ascii=False,sort_keys=True,indent=2),encoding="utf-8")
    return {"caption_sha256":sha(revised),"caption_chars":len(revised.decode()),"tanzil_notice_sha256":sha(notice)}
def main():
    pw=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
    archive=ROOT/"release_input"/"review-encrypted.7z"
    require(archive.is_file() and archive.stat().st_size<=4000000,"RELEASE_ARCHIVE")
    with tempfile.TemporaryDirectory() as tmp:
        rc=subprocess.run(["7z","x","-p"+pw,"-o"+tmp,"-y",str(archive)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        require(rc.returncode==0,"RELEASE_DECRYPT")
        draft=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
        q,h=quran(2,153),hadith("3298")
        m=verify_bundle(tmp,q,h,draft)
        print("RELEASE_EXACT_ASSET_PASS "+json.dumps(m,sort_keys=True))
        revised=prepare_caption(tmp,q,h,draft)
        encrypt(tmp,ROOT/"release-review-encrypted.7z",pw)
        print("RELEASE_CAPTION_NOTICE_PASS "+json.dumps(revised,sort_keys=True))
    print("RELEASE_HOLD: independent approval, source rights, final visual review and production reservation not certified")
if __name__=="__main__":
    try:main()
    except Exception:sys.exit("RELEASE_PREFLIGHT_FAILED: no publication or raw source output")
