"""Synthetic code-point fixtures only. No religious texts or private mappings."""
import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"roman"))
import roman_urdu_engine as e
import roman_urdu_reviewer as reviewer
import human_review as human

# Nonlinguistic constructed strings, not a reviewed mapping or Urdu corpus.
A=chr(0x67e)*3
B=chr(0x686)*3
C=chr(0x691)*3
M={A:"aaa",B:"bbb",C:None}
class MappingTests(unittest.TestCase):
    def test_order_and_count(self):
        src=A+" "+B+" "+A
        roman,alignment=e._render(src,M)
        self.assertEqual(roman,"aaa bbb aaa")
        self.assertEqual(e.verify_alignment(src,roman,alignment,M),3)
        self.assertEqual([r["position"] for r in alignment],[1,2,3])
    def test_spaces_punctuation_digits(self):
        src=A+"،  "+B+"؟\n"+chr(0x6f2)
        roman,a=e._render(src,M)
        self.assertEqual(roman,"aaa,  bbb?\n2")
        self.assertEqual(e.verify_alignment(src,roman,a,M),2)
    def test_unknown_and_ambiguous(self):
        for src in (A+" "+C,chr(0x67a)*3):
            with self.assertRaises(e.ReviewRequired):e._render(src,M)
    def test_no_normalization(self):
        with self.assertRaises(e.ReviewRequired):e._render(A+chr(0x64e),M)
    def test_reject_other_script_and_controls(self):
        for char in ("X",chr(0x905),chr(0x202e),chr(0x200d),chr(0x00a0)):
            with self.assertRaises(e.ReviewRequired):e.tokenize(A+char)
    def test_tampered_output(self):
        src=A+" "+B;roman,a=e._render(src,M)
        for bad in ("bbb aaa","aaa","aaa bbb ccc","AAA bbb","aaa bbb!",chr(0x905)):
            with self.assertRaises(e.ReviewRequired):e.verify_alignment(src,bad,a,M)
    def test_tampered_alignment(self):
        src=A+" "+B;roman,a=e._render(src,M)
        with self.assertRaises(e.ReviewRequired):e.verify_alignment(src,roman,list(reversed(a)),M)
    def test_profile_duplicate(self):
        row={"urdu":A,"roman":"aaa","status":"REVIEWED","evidence_id":"fixture"}
        with self.assertRaises(e.ReviewRequired):e._profile_map({"schema_version":1,"entries":[row,row]})
    def test_profile_bad_output(self):
        for roman in ("aaa bbb","",chr(0x905),"aaa\nbbb"):
            row={"urdu":A,"roman":roman,"status":"REVIEWED","evidence_id":"fixture"}
            with self.assertRaises(e.ReviewRequired):e._profile_map({"schema_version":1,"entries":[row]})
    def test_profile_no_guessed_ambiguity(self):
        row={"urdu":A,"roman":"aaa","status":"AMBIGUOUS"}
        with self.assertRaises(e.ReviewRequired):e._profile_map({"schema_version":1,"entries":[row]})
    def test_profile_valid_synthetic(self):
        rows=[{"urdu":A,"roman":"aaa","status":"REVIEWED","evidence_id":"fixture"},{"urdu":B,"roman":None,"status":"AMBIGUOUS"}]
        self.assertEqual(e._profile_map({"schema_version":1,"entries":rows}),{A:"aaa",B:None})
class SafetyTests(unittest.TestCase):
    def test_real_rights_gate_blocks_quran_and_hadith(self):
        with patch.object(e,"load_approved_profile") as profile,patch.object(e.quran_source,"translation") as q,patch.object(e.hadith_source,"approved_hadith") as h:
            for provider,ref in (("quranenc","1:1"),("hadeethenc","1")):
                with self.assertRaises(e.RightsBlocked):e.build_candidate(provider,ref)
            profile.assert_not_called();q.assert_not_called();h.assert_not_called()
    def test_profile_not_approved(self):
        with self.assertRaises(e.ReviewRequired):e.load_approved_profile()
    def test_private_profile_pin_and_tampering(self):
        today=datetime.datetime.now(datetime.timezone.utc).date()
        profile={"schema_version":1,"id":"synthetic-profile","version":"test","reviewer_id":"fixture","evidence_id":"fixture","reviewed_on":today.isoformat(),"review_due_on":(today+datetime.timedelta(days=1)).isoformat(),"entries":[{"urdu":A,"roman":"aaa","status":"REVIEWED","evidence_id":"fixture"}]}
        raw=json.dumps(profile).encode()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"config").mkdir()
            (root/"config/master_rules.json").write_text(json.dumps({"transliteration":{"mode":"DETERMINISTIC_RULE_BASED_ONLY","ai_generation_allowed":False,"profile_approval_status":"APPROVED","approved_mapping_profile_id":profile["id"]}}))
            pin={k:profile[k] for k in ("id","version","reviewer_id","evidence_id","reviewed_on","review_due_on")}
            pin.update(status="APPROVED",sha256=e.sha(raw))
            (root/"config/roman_urdu_config.json").write_text(json.dumps({"profile":pin}))
            file=root/"private.json";file.write_bytes(raw)
            with patch.object(e,"ROOT",root),patch.dict(os.environ,{"DEENFLOW_ROMAN_PROFILE_PATH":str(file)}):
                mapping,_=e.load_approved_profile()
                self.assertEqual(mapping,{A:"aaa"})
                file.write_bytes(raw+b" ")
                with self.assertRaisesRegex(e.ReviewRequired,"hash mismatch"):e.load_approved_profile()
    def test_candidate_preserves_audit_and_never_publishes(self):
        entry={"source_id":"fixture","edition":"fixture","version":"1","translator":"fixture","publisher":"fixture","attribution":"fixture","source_url":"https://example.invalid","evidence_id":"fixture"}
        pin={"id":"fixture","version":"1","sha256":"a"*64}
        record={"translation":A+" "+B,"id":"1:1","source":entry,"payload_sha256":"b"*64}
        with patch.object(e,"current_rights",return_value=entry),patch.object(e,"load_approved_profile",return_value=(M,pin)),patch.object(e.quran_source,"translation",return_value=record):
            result=e.build_candidate("quranenc","1:1")
            self.assertEqual(result["roman"],"aaa bbb")
            self.assertEqual(result["audit"]["urdu_sha256"],e.sha(record["translation"].encode()))
            self.assertEqual(result["audit"]["word_count"],2)
            self.assertFalse(result["publishable"])
            self.assertEqual(result["status"],"REVIEW_REQUIRED")
    def test_source_record_mismatch(self):
        with patch.object(e,"current_rights",return_value={}),patch.object(e,"load_approved_profile",return_value=(M,{})),patch.object(e.quran_source,"translation",return_value={"translation":A,"id":"1:2","source":{}}):
            with self.assertRaises(e.ReviewRequired):e.build_candidate("quranenc","1:1")
    def test_critic_blocked_before_network(self):
        with patch.object(reviewer.cf,"api") as api:
            with self.assertRaises(e.RightsBlocked):reviewer.review_reference("quranenc","1:1")
            api.assert_not_called()
    def test_critic_disabled_even_with_mock_rights(self):
        with patch.object(reviewer,"current_rights",return_value={}),patch.object(reviewer.cf,"api") as api:
            with self.assertRaises(e.ReviewRequired):reviewer.review_reference("quranenc","1:1")
            api.assert_not_called()
    def test_critic_schema_and_rewrite_rejected(self):
        good={k:True for k in reviewer.CHECKS}
        self.assertEqual(reviewer.parse_review(json.dumps(good)),good)
        for bad in ({**good,"rewritten":"fixture"},{**good,"same_words":"true"},{},[]):
            with self.assertRaises(e.ReviewRequired):reviewer.parse_review(json.dumps(bad))
    def test_critic_doubt_retained(self):
        result={k:True for k in reviewer.CHECKS};result["no_ambiguity"]=False
        self.assertFalse(all(reviewer.parse_review(json.dumps(result)).values()))
    def test_no_authorized_human_receipt(self):
        with self.assertRaises(e.ReviewRequired):human.validate_receipt({},{"reviewer_id":"fixture"})
    def test_review_digest_changes_with_text(self):
        candidate={"audit":{},"urdu":A,"roman":"aaa","alignment":[]}
        first=human.review_digest(candidate)
        candidate["roman"]="bbb"
        self.assertNotEqual(first,human.review_digest(candidate))
    def test_policy_stays_disabled(self):
        cfg=json.loads((e.ROOT/"config/roman_urdu_config.json").read_text())
        self.assertFalse(cfg["production_allowed"])
        self.assertFalse(cfg["public_output_allowed"])
        self.assertFalse(cfg["independent_review"]["enabled"])
        self.assertEqual(cfg["human_review"]["initial_supervised_posts"],14)
if __name__=="__main__":unittest.main(verbosity=2)
