import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase17_compliance as p
class Compliance(unittest.TestCase):
    def setUp(self):
        self.d={"writer":p.ce.fixture_writer(),"source_metadata":{"ayah_id":"4:10","canonical_candidate":"bukhari:2766","hadith_provider_id":"3331"}}
        self.q={"attribution":"Fixture Quran provider","source_notice":"Quran exact notice"}
        self.h={"version":"v1","source_notice":"Hadith exact notice"}
    def test_full_notice(self):
        caption,style=p.full_caption(self.d,self.q,self.h,"Tanzil exact notice")
        self.assertEqual(style,"FULL_FORMAT")
        for n in ("Quran exact notice","Hadith exact notice","Tanzil exact notice","HadeethEnc.com"):self.assertIn(n,caption)
    def test_no_truncation(self):
        with self.assertRaisesRegex(p.SmokeError,"FULL_NOTICE_CAPTION_LIMIT"):
            p.full_caption(self.d,self.q,self.h,"x"*2201)
if __name__=="__main__":unittest.main()
