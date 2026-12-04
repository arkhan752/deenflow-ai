"""Retain exact inspected synthetic media in versioned GitHub Pages site.
No source text, secrets, new AI calls or production artifacts."""
import json,re,sys
from pathlib import Path
from phase9_daily import ROOT,config,get,manifest,canonical,sha,SmokeError
DATE="2026-12-05"
def immutable_write(path,raw):
    if path.is_symlink():raise SmokeError("Archive symlink rejected")
    if path.exists():
        if not path.is_file() or path.read_bytes()!=raw:raise SmokeError("Archive conflict; never overwrite")
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw)
def archive(site=None,fetch=get):
    site=Path(site or ROOT/"site")
    c=config();review=json.loads((ROOT/"config/phase8_preview_review.json").read_text())
    m=manifest(DATE,review)
    base=c["pages_base"]
    index,kind=fetch(base+"phase8-preview/",65536)
    if kind!="text/html" or b"PHASE8_SYNTHETIC_PREVIEW_ONLY" not in index:raise SmokeError("Unverified preview index")
    rawmanifest,kind=fetch(base+"test/manifest/"+DATE+".json",65536)
    if rawmanifest!=(canonical(m)+"\n").encode():raise SmokeError("Public manifest differs from review")
    items=[("phase8-preview/index.html",index),("test/manifest/"+DATE+".json",rawmanifest)]
    for row in m["slides"]:
        name=f"slide-{row['position']}.jpg"
        raw,kind=fetch(row["url"],512000)
        if kind!="image/jpeg" or sha(raw)!=row["sha256"]:raise SmokeError("Public archive hash mismatch")
        preview,kind=fetch(base+"phase8-preview/"+name,512000)
        if kind!="image/jpeg" or preview!=raw:raise SmokeError("Preview hash mismatch")
        items.extend([("phase8-preview/"+name,raw),("test/media/"+DATE+"/"+name,raw)])
    for path,raw in items:immutable_write(site/path,raw)
    print("PHASE9_ARCHIVE_PASS: 12 exact synthetic files retained; no overwrite")
def verify_local(site=None):
    site=Path(site or ROOT/"site")
    review=json.loads((ROOT/"config/phase8_preview_review.json").read_text());m=manifest(DATE,review)
    if (site/"test/manifest"/(DATE+".json")).read_bytes()!=(canonical(m)+"\n").encode():raise SmokeError("Archived manifest mismatch")
    if b"PHASE8_SYNTHETIC_PREVIEW_ONLY" not in (site/"phase8-preview/index.html").read_bytes():raise SmokeError("Archived preview marker missing")
    for row in m["slides"]:
        name=f"slide-{row['position']}.jpg"
        for p in (site/"phase8-preview"/name,site/"test/media"/DATE/name):
            if sha(p.read_bytes())!=row["sha256"]:raise SmokeError("Archived JPEG mismatch")
    print("PHASE9_ARCHIVE_READBACK_PASS")
if __name__=="__main__":
    try:
        if sys.argv[1:]==["verify"]:verify_local()
        elif not sys.argv[1:]:archive();verify_local()
        else:raise SmokeError("Unknown archive mode")
    except (SmokeError,OSError):sys.exit("BLOCKED: archive unavailable or conflict; no overwrite")
