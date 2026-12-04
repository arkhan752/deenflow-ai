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
        except VisualError:checks[label]="HOLD_LAYOUT_OR_GLYPH"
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
    print("PHASE9_CANDIDATE_HOLD: no independent reviewer or production approval; no image or source text persisted")
if __name__=="__main__":
    try:run()
    except Exception:sys.exit("HOLD: live source or layout preflight failed; no source text logged")
