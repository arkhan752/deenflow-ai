"""Render the entire first real-source review candidate privately in RAM.
Default diagnostic retains no source assets. Explicit private export may collect bytes for encrypted review only.
No claim of rights, editorial approval, AI critic pass or publication readiness.
"""
import io,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","editorial","visual"):
    sys.path.insert(0,str(ROOT/folder))
import content_engine as ce
import renderer as r
import premium
from verbatim_source import quran,hadith
from PIL import Image,ImageDraw
from source_common import SourceError
def make_caption(q,h,w):
    credits=[q[k] for k in ("id","attribution","version","source_url","source_notice")]+[h[k] for k in ("id","reference","grade","attribution","version","source_url","source_notice")]
    caption="\n\n".join([w["caption"],*credits," ".join(w["hashtags"])])
    if len(caption)>2200 or any(value not in caption for value in credits):raise SourceError("Caption exceeds or loses exact metadata")
    return caption
def evidence_slide(bg,n,record):
    fields=[("arabic","arabic",56,42),("urdu","urdu",48,36),("footnotes","urdu",36,28)] if n==2 else [("urdu","urdu",50,36),("reference","urdu",32,24)]
    # Full evidence and readable exact references; long notices are retained in
    # companion caption for review, not deemed sufficient for final reuse rights.
    for reduction in range(0,18,2):
        im,d,b=r.base(bg,n,review_preview=True)
        title="Surah Al-Baqarah 2:153" if n==2 else "Sahih Muslim 2999"
        r.block(d,title,(104,160,976,212),"bold",32,28,b,"heading")
        y=236
        try:
            for field,role,maximum,minimum in fields:
                value=record[field]
                if not value:continue
                size=max(minimum,maximum-reduction)
                r.block(d,value,(104,y,976,1090),role,size,size,b,field,direction="rtl",align="right",source_id=record["id"],expected_hash=record.get(field+"_sha256",r.sha(value.encode())))
                y=max(line["ink_box"][3] for line in b[-1]["lines"])+22
            if n==3:
                r.block(d,record["grade"],(104,1098,250,1140),"urdu",28,24,b,"grade",direction="rtl",align="right",expected_hash=r.sha(record["grade"].encode()))
            credit=("Tanzil | QuranEnc " if n==2 else "HadeethEnc ")+record["version"]
            r.block(d,credit,(290,1098,976,1160),"latin",26,24,b,"provider",align="right")
            return im,b
        except r.VisualError:continue
    raise r.VisualError("Private evidence slide overflow")
def build(q,h,draft,*,background=None,collect=None):
    if draft.get("status")!="REVIEW_REQUIRED" or draft.get("publishable") is not False or q["id"]!="2:153" or h["id"]!="3298" or h["grade"]!="صحيح" or not any("2999" in h[k] for k in ("reference","attribution")):raise SourceError("Candidate mismatch")
    w=ce.validate_writer(draft["writer"]);caption=make_caption(q,h,w)
    notes=draft.get("visual_summaries",{})
    if set(notes)!={"quran","hadith"}:raise SourceError("Premium diagram summaries required")
    notes={k:ce.roman(v,110,k) for k,v in notes.items()}
    if r.settings().get("premium_review",{}).get("profile")!="premium_emerald_gold_v1":raise SourceError("Unknown visual profile")
    bg=r.local_background() if background is None else background
    images=[]
    slides=[{"position":1,"title":w["title"],"introduction":w["introduction"]},{"position":4,"relationship_kind":"THEMATIC","text":w["understanding"]},{"position":5,"actions":w["actions"],"cta":w["cta"]}]
    ordinary={s["position"]:s for s in slides}
    for n in range(1,6):
        if n in (2,3):
            im,blocks=premium.evidence(bg,n,q if n==2 else h,"Surah Al-Baqarah 2:153" if n==2 else draft["reference"]["canonical"],notes["hadith"])
        else:im,blocks=premium.ordinary(bg,ordinary[n],notes)
        for b in blocks:
            if r.sha(b["text"].encode())!=b["sha256"] or b["source_sha256"] is not None and b["source_sha256"]!=b["sha256"]:raise r.VisualError("Text integrity")
        out=io.BytesIO();im.save(out,format="JPEG",quality=90,optimize=True)
        raw=out.getvalue()
        with Image.open(io.BytesIO(raw)) as check:
            if check.size!=(1080,1350) or check.format!="JPEG":raise r.VisualError("Image format")
            check.load()
        if len(raw)>512000:raise r.VisualError("Image size")
        if collect is not None:collect(n,raw)
        images.append({"position":n,"sha256":r.sha(raw),"bytes":len(raw),"evidence_fields":[b["field"] for b in blocks if b["source_sha256"] is not None]})
    return {"scope":"PRIVATE_REVIEW_ONLY","design_profile":"premium_emerald_gold_v1","summary_status":"ORIGINAL_EDITORIAL_REVIEW_REQUIRED","publishable":False,"status":"HOLD","review_draft_sha256":ce.digest(draft),"source_hashes":{"quran_arabic":q["arabic_sha256"],"quran_urdu":q["urdu_sha256"],"quran_notice":r.sha(q["source_notice"].encode()),"hadith_urdu":h["urdu_sha256"],"hadith_notice":r.sha(h["source_notice"].encode())},"caption_chars":len(caption),"caption_sha256":r.sha(caption.encode()),"slides":images,"credit_placement":"CAPTION_REVIEW_REQUIRED","background":"LOCAL_PLACEHOLDER" if background is None else "FLUX_UNREVIEWED","independent_review":"PENDING"}
def main():
    draft=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
    result=build(quran(2,153),hadith("3298"),draft)
    print("PHASE9_PRIVATE_CAROUSEL "+json.dumps(result,sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception:sys.exit("PHASE9_PRIVATE_CAROUSEL_HOLD: source, layout or draft check failed; no content persisted")
