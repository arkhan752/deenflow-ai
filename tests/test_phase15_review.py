import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase15_review as p
class Review(unittest.TestCase):
    def test_critic_requires_all_checks(self):
        obj={"decision":"PASS","checks":dict.fromkeys(p.CHECKS,True),"issues":[]}
        self.assertTrue(p.parse_critic({"response":obj})[1])
        obj["checks"][p.CHECKS[0]]=False
        self.assertFalse(p.parse_critic({"response":obj})[1])
        obj["checks"][p.CHECKS[0]]="true"
        with self.assertRaises(Exception):p.parse_critic({"response":obj})
    def test_backup_batches_are_disjoint_bounded_and_stable(self):
        from daily_backup import candidate_batches
        self.assertEqual(candidate_batches([]),[])
        self.assertEqual(candidate_batches(list(range(5))),[list(range(5))])
        self.assertEqual(candidate_batches(list(range(25))),[list(range(8)),list(range(8,16))])
    def test_layout_backup_only_for_exact_overflow(self):
        from daily_backup import layout_overflow
        for reason in ("Text overflow at minimum font size: footnotes",
                       "Text overflow at minimum font size: reference",
                       "Text overflow at minimum font size: arabic",
                       "Text overflow at minimum font size: urdu",
                       "Premium evidence overflow; do not truncate"):
            self.assertTrue(layout_overflow(reason))
        for reason in (None, "VisualError", "SOURCE_CHANGED", "Font missing glyphs: U+1234",
                       "Text overflow at minimum font size: title"):
            self.assertFalse(layout_overflow(reason))
    def test_policy(self):
        c=p.settings()
        self.assertFalse(c["automatic_regeneration"]);self.assertEqual(c["max_image_attempts_per_date"],1)
        self.assertFalse(c["publishable"]);self.assertFalse(c["source_text_to_ai"])
    def test_locked_critic_does_not_infer(self):
        d={"topic_id":"huqooq-04","writer":p.ce.fixture_writer()}
        def query(sql,params=None):
            return [{"outcome":"REJECT","detail":"{}"}]
        with self.assertRaisesRegex(p.SmokeError,"CRITIC_ALREADY_ATTEMPTED"):
            p.review_critic(query,"key",d,"hash",None,{},lambda *a:self.fail("unexpected inference"))
    def test_general_rights_require_general_source_ids(self):
        self.assertNotIn("first-release"," ".join(p.settings()["source_ids"]))
        result=p.rights(lambda *a:[{"rights_status":"PENDING","social_media_allowed":0,"evidence_id":None,"source_version":"v1"}])
        self.assertEqual(set(result.values()),{"PENDING"})
if __name__=="__main__":unittest.main()
