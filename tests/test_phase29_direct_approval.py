import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase29_direct_approval as p
class DirectApproval(unittest.TestCase):
    def test_quote_requires_full_attributed_delimited_verse(self):
        # Synthetic text only: test matching algorithm, not religious source approval.
        v="كلمة اولى وثانية وثالثة ورابعة وخامسة"
        self.assertTrue(p.explicit_quote(v,"قال الله تعالى: {"+v+"}"))
        self.assertFalse(p.explicit_quote(v,v))
        self.assertFalse(p.explicit_quote(v,"قال الله تعالى: {"+v+" زيادة}"))
        self.assertFalse(p.explicit_quote(v,"قال الله تعالى: {"+v[:-7]+"}"))
        self.assertFalse(p.explicit_quote(v,"قال الله تعالى: {"+v+"} قال الله تعالى: {"+v+"}"))
        self.assertFalse(p.explicit_quote("كلمة","قال الله تعالى: {كلمة}"))
    def test_scope(self):
        self.assertFalse(p.eligible({"topic_id":"iman-09","ayah_id":"33:5","hadith_provider_id":"58144"}))
        self.assertFalse(p.eligible({"topic_id":"muamlaat-05","ayah_id":"2:280","hadith_provider_id":"3753"}))
    def test_receipt_binding_and_tamper_rejection(self):
        key="SOURCE27-"+"a"*32
        c={"topic_id":"ibadat-03","ayah_id":"1:2","hadith_provider_id":"123"}
        ev={"canonical_id":"muslim:123","canonical_evidence_status":"EXPLICIT_SINGLE_REFERENCE","source_metadata":{"ayah_id":"1:2","hadith_provider_id":"123","grade":"SAHIH_SOURCE_METADATA","quran_arabic_sha256":"a"*64,"hadith_urdu_sha256":"b"*64}}
        r=p.review_record(c,ev,key,"2026-12-06T00:00:00+00:00")
        proof={"method":p.VERSION,"verification_sha256":p.digest(ev),"quran_arabic_sha256":"a"*64,"hadith_arabic_sha256":"c"*64,"hadith_urdu_sha256":"b"*64,"local_signals":{"quran_topic_signal":True,"hadith_topic_signal":True},"full_explicit_quote":True,"qualified_religious_review":False}
        seed=p.direct_seed(c,ev,r,key)
        data={"proof":proof,"review":r,"seed_sha256":p.digest(seed),"qualified_religious_review":False,"approval_basis":p.VERSION}
        self.assertEqual(p.bound_seed(c,ev,key,data),seed)
        self.assertEqual(seed["automated_evidence_guardrails"],p.GUARDRAILS)
        self.assertEqual(seed["approval_basis"],p.VERSION)
        for field,value in [("full_explicit_quote",False),("qualified_religious_review",True),("hadith_urdu_sha256","d"*64)]:
            bad=copy.deepcopy(data);bad["proof"][field]=value
            with self.assertRaises(p.SmokeError):p.bound_seed(c,ev,key,bad)
        bad=copy.deepcopy(data);bad["review"]["reviewer_id"]="human-scholar"
        with self.assertRaises(p.SmokeError):p.bound_seed(c,ev,key,bad)
if __name__=="__main__":unittest.main()
