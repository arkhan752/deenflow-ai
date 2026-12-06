import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase28_semantic as p
from phase28_memory import notes_snapshot,bound_text
from phase28_review import validate,label_digest
from phase14_generation import ce
class MemoryReview(unittest.TestCase):
    def test_notes_snapshot_is_bound(self):
        d={"writer":ce.fixture_writer()}
        notes={"quran":"Asal ayat parhein.","hadith":"Asal hadith parhein."}
        s=notes_snapshot(d,notes)
        r={"semantic_snapshot":s,"draft_sha256":s["draft_sha256"],"semantic_text_sha256":s["text_sha256"]}
        self.assertTrue(bound_text(d,r,current_policy=True))
        with self.assertRaises(Exception):bound_text(d,{**r,"semantic_text_sha256":"0"*64})
    def test_label_review_digest_and_coverage(self):
        data,_,_,ds=p.load()
        report={"dataset_sha256":ds,"labels_sha256":label_digest(data),"reviewer_id":"fixture-only","review_date":"2026-01-01","independent_review_attested":True,"decision":"APPROVE_ALL_LABELS","approved_ids":[r["id"] for r in data["pairs"]]}
        self.assertFalse(validate(report,data,ds)["reviewer_identity_independently_verified"])
        for patch in ({"dataset_sha256":"bad"},{"approved_ids":[]},{"independent_review_attested":False}):
            with self.assertRaises(Exception):validate({**report,**patch},data,ds)
if __name__=="__main__":unittest.main()
