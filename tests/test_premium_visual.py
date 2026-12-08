"""Premium design regression; offline, never uses real religious evidence."""
import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"visual"))
try:
    from PIL import Image,features
    HAS_RENDER=features.check_feature("raqm") and any(Path("/usr/share/fonts").rglob("Amiri-Regular.ttf"))
except ImportError:HAS_RENDER=False
@unittest.skipUnless(HAS_RENDER,"Rendering dependencies required")
class PremiumTests(unittest.TestCase):
    def setUp(self):
        import premium,renderer
        self.p= premium;self.r=renderer
        self.bg=Image.new("RGB",(1080,1350),"#45654a")
        self.notes={"quran":"Pehli farzi misaal","hadith":"Doosri farzi misaal"}
    def test_header_and_diagram(self):
        im,b=self.p.ordinary(self.bg,{"position":4,"text":"Waqt ka khayal rakhein.","relationship_kind":"THEMATIC"},self.notes)
        self.assertEqual(im.size,(1080,1350))
        fields={x["field"]:x["text"] for x in b}
        self.assertEqual(fields["brand"],"DeenFlow")
        self.assertEqual(fields["brand_accent"],"AI")
        self.assertEqual(fields["summary_quran"],self.notes["quran"])
        self.assertEqual(fields["summary_hadith"],self.notes["hadith"])
    def test_evidence_remains_exact(self):
        e,_=self.r.fixture()
        # Nonreligious RTL metadata fixture (not an authenticity grade).
        e["hadith"]["reference"]="آزمائشی حوالہ"
        e["hadith"]["grade"]="آزمائش"
        for n,key in ((2,"quran"),(3,"hadith")):
            record=e[key]
            im,b=self.p.evidence(self.bg,n,record,"Farzi misaal",self.notes["hadith"])
            self.assertEqual(im.size,(1080,1350))
            for field in (["arabic","urdu","footnotes"] if n==2 else ["urdu","reference","grade"]):
                block=next(x for x in b if x["field"]==field)
                self.assertEqual(block["text"],record[field])
                self.assertEqual(block["source_sha256"],self.r.sha(record[field].encode()))
    def test_long_evidence_holds(self):
        e,_=self.r.fixture()
        record=e["hadith"]
        record["urdu"]=record["urdu"]*500
        record["urdu_sha256"]=self.r.sha(record["urdu"].encode())
        with self.assertRaises(self.r.VisualError):self.p.evidence(self.bg,3,record,"Farzi misaal","Khulasa")
    def test_moderately_long_footnotes_fit_compact_panel_without_truncation(self):
        e,_=self.r.fixture()
        q=e["quran"]
        q["footnotes"]=((q["footnotes"]+" ") * 18).strip()
        q["footnotes_sha256"]=self.r.sha(q["footnotes"].encode())
        im,b=self.p.evidence(self.bg,2,q,"Quran (Tilawat)","Khulasa")
        self.assertEqual(im.size,(1080,1350))
        fn=next(x for x in b if x["field"]=="footnotes")
        self.assertEqual(fn["text"],q["footnotes"])
        self.assertEqual(fn["source_sha256"],q["footnotes_sha256"])
        self.assertGreaterEqual(fn["font_size"],23)
if __name__=="__main__":unittest.main()
