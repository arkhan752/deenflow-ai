"""Caption layout tests using fabricated software-test records, not religious text."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "editorial"))
from caption_format import format_reader_caption
class CaptionFormat(unittest.TestCase):
    def setUp(self):
        self.w={"title":"Waqt ka khayal","caption":"Waqt ki pabandi karein.","actions":["Pehle se tay karein.","Waqt par aayein.","Der ho to batayein."],"cta":"Aaj kya badlein?","hashtags":["#Waqt","#Aadat","#Amal"]}
        self.q={"id":"FIXTURE-Q","attribution":"Fixture translator","version":"v1","source_url":"https://example.invalid/q","source_notice":"FIXTURE RAW NOTICE Q"}
        self.h={"id":"FIXTURE-H","reference":"Fixture reference","canonical_id":"fixture:1","attribution":"Fixture provider","version":"v2","source_url":"https://example.invalid/h","source_notice":"FIXTURE RAW NOTICE H"}
    def test_readable_order_and_exact_credits(self):
        c=format_reader_caption(self.w,self.q,self.h)
        labels=["Waqt ka khayal","Waqt ki pabandi","Apni zindagi mein:","Aaj kya badlein?","Quran aur Hadith ke hawale:","Asal zaraye:","#Waqt"]
        self.assertEqual(sorted(c.index(x) for x in labels),[c.index(x) for x in labels])
        for x in ("FIXTURE-Q","Fixture reference","fixture:1","FIXTURE-H","Fixture translator","Fixture provider","v1","v2",self.q["source_url"],self.h["source_url"]):self.assertIn(x,c)
        self.assertNotIn("FIXTURE RAW NOTICE",c)
        self.assertEqual(self.q["source_notice"],"FIXTURE RAW NOTICE Q")
        self.assertEqual(self.h["source_notice"],"FIXTURE RAW NOTICE H")
    def test_overflow_is_hold(self):
        self.w["caption"]="X"*2200
        with self.assertRaisesRegex(ValueError,"CAPTION_LENGTH_HOLD"):format_reader_caption(self.w,self.q,self.h)
if __name__=="__main__":unittest.main()
