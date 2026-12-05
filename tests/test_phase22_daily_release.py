import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase22_daily_release as p
class Approval(unittest.TestCase):
    def fixture(self):
        return {"date":"2026-12-07","owner_attested":True,"independent_review_attested":True,"visual_review_attested":True,"caption_review_delegated":True,"hosting_authorized":True,"release_authorized":True,"scope":"EXACT_DAILY_SUPERVISED_REVIEW","owner_statement":"fixture only","relationship_brief":"fixture","relationship_kind":"DIRECT","draft_sha256":"a"*64,"archive_sha256":"b"*64,"caption_sha256":"c"*64,"slides":[{"position":i,"sha256":"d"*64} for i in range(1,6)],"artifact_run_id":123,"canonical_id":"bukhari:1","relationship_evidence_links":["https://example.com/a","https://example.com/b"]}
    def test_exact_approval(self):
        a=self.fixture()
        self.assertEqual(p.approval(a,a["date"]),a)
        for key,value in (("independent_review_attested",False),("caption_sha256","bad"),("date","2026-12-08"),("release_authorized",False),("artifact_run_id",0)):
            with self.assertRaises(p.SmokeError):p.approval({**a,key:value},"2026-12-07")
    def test_no_blanket_approval(self):
        with self.assertRaises(p.SmokeError):p.approval({},"2026-12-07")
if __name__=="__main__":unittest.main()
