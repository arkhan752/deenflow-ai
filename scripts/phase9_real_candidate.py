"""Private candidate research/layout test; never upload, save or transmit religious text to AI."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for directory in ("research","visual","editorial"):
    sys.path.insert(0,str(ROOT/directory))
from verbatim_source import quran,hadith
from source_common import SourceError
from renderer import block,VisualError
from PIL import Image,ImageDraw
def run():
    q=quran(2,153);h=hadith("3298")
    if q["id"]!="2:153" or h["id"]!="3298" or h["grade"]!="صحيح" or not any("2999" in h[k] for k in ("reference","attribution")):raise SourceError("Candidate reference mismatch")
    print("PHASE9_CANDIDATE_SOURCE_PASS: Quran 2:153; HadeethEnc 3298 / Muslim 2999; candidate only",flush=True)
    # Test each exact source text field against current renderer's slots.
    # Full original notices must fit too. No image output, even on success.
    d=ImageDraw.Draw(Image.new("RGB",(1080,1350),"white"))
    checks={}
    def fit(label,value,region,role,maxsize,minsize,rtl=False,hashval=None):
        if value is None or value=="":checks[label]="NOT_REQUIRED";return
        try:
            b=[];block(d,value,region,role,maxsize,minsize,b,label,direction="rtl" if rtl else "ltr",align="right" if rtl else "left",expected_hash=hashval)
            checks[label]="PASS"
        except VisualError as exc:
            message=str(exc)
            checks[label]="HOLD_GLYPH" if message.startswith("Font missing glyphs") else "HOLD_CONTROL" if "separator" in message or "control" in message else "HOLD_OVERFLOW"
    fit("quran_arabic",q["arabic"],(116,258,964,485),"arabic",68,42,True,q["arabic_sha256"])
    fit("quran_urdu",q["urdu"],(116,540,964,770),"urdu",60,40,True,q["urdu_sha256"])
    fit("quran_footnotes",q["footnotes"],(116,790,964,875),"urdu",36,32,True)
    fit("hadith_urdu",h["urdu"],(145,295,935,665),"urdu",68,40,True,h["urdu_sha256"])
    for prefix,record,top in (("quran",q,905),("hadith",h,800)):
        fields=["reference","grade","id","version","attribution","source_url","source_notice"] if prefix=="hadith" else ["id","version","attribution","source_url","source_notice"]
        import re
        for i,key in enumerate(fields):
            value=record[key];rtl=bool(re.search(r"[\u0600-\u06ff]",value))
            fit(prefix+"_"+key,value,(110,top+i*48,970,top+i*48+45),"urdu" if rtl else "latin",28 if rtl else 26,23,rtl)
    print("PHASE9_PRIVATE_LAYOUT "+json.dumps(checks,sort_keys=True),flush=True)
    # Private alternative: larger text regions and exact attribution/notice
    # attachment in the caption, subject to explicit reuse/layout review.
    checks={}
    fit("quran_arabic",q["arabic"],(104,230,976,470),"arabic",58,42,True,q["arabic_sha256"])
    fit("quran_urdu",q["urdu"],(104,495,976,730),"urdu",52,40,True,q["urdu_sha256"])
    fit("quran_footnotes",q["footnotes"],(104,750,976,1130),"urdu",38,32,True)
    fit("hadith_urdu",h["urdu"],(104,230,976,1010),"urdu",56,40,True,h["urdu_sha256"])
    fit("hadith_reference",h["reference"],(104,1030,976,1160),"urdu",30,23,True)
    # Test complete original source notices and metadata, not abbreviated credits.
    caption_fields=[q[k] for k in ("id","attribution","version","source_url","source_notice")]+[h[k] for k in ("id","reference","grade","attribution","version","source_url","source_notice")]
    caption="\n\n".join(caption_fields)
    if any(x not in caption for x in caption_fields):raise SourceError("Caption integrity mismatch")
    print("PHASE9_FLEXIBLE_LAYOUT "+json.dumps({"checks":checks,"exact_source_credit_caption_chars":len(caption),"room_for_450_char_commentary":len(caption)+452<=2200,"source_notice_placement":"CANDIDATE_NOT_APPROVED"},sort_keys=True),flush=True)

    # Try a bounded adaptive layout on a fresh canvas per trial.
    # Never shorten evidence, reduce below the minimum, or publish a failed trial.
    def adaptive(fields):
        from renderer import M,W,H
        for heights in ((200,230,600),(190,200,640),(160,190,680),(140,180,710),(740,290),(690,340),(620,410)):
            if len(heights)!=len(fields):continue
            trial=ImageDraw.Draw(Image.new("RGB",(W,H),"white"));b=[];y=220
            try:
                for (label,value,role,maximum,minimum,expected),height in zip(fields,heights):
                    if value is not None and value!="":
                        block(trial,value,(M+12,y,W-M-12,y+height),role,maximum,minimum,b,label,direction="rtl",align="right",expected_hash=expected)
                    y+=height+12
                if all(x["font_size"]>=24 for x in b):return {"status":"PASS","font_sizes":{x["field"]:x["font_size"] for x in b}}
            except VisualError:continue
        return {"status":"HOLD_OVERFLOW_OR_GLYPH"}
    qfit=adaptive([("arabic",q["arabic"],"arabic",56,42,q["arabic_sha256"]),("urdu",q["urdu"],"urdu",48,36,q["urdu_sha256"]),("footnotes",q["footnotes"],"urdu",36,28,None)])
    hfit=adaptive([("urdu",h["urdu"],"urdu",50,36,h["urdu_sha256"]),("reference",h["reference"],"urdu",32,24,None)])
    print("PHASE9_ADAPTIVE_LAYOUT "+json.dumps({"quran":qfit,"hadith":hfit,"scope":"PRIVATE_EVIDENCE_ONLY","credit_placement":"HOLD"},sort_keys=True),flush=True)
    print("PHASE9_CANDIDATE_HOLD: no independent reviewer or production approval; no image or source text persisted")
if __name__=="__main__":
    try:run()
    except Exception:sys.exit("HOLD: live source or layout preflight failed; no source text logged")
