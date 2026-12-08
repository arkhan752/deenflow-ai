"""Caption layout tests using fabricated software-test records, not religious text."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "editorial"))
from caption_format import format_reader_caption, verified_collection_reference
class CaptionFormat(unittest.TestCase):
    def setUp(self):
        self.w={"title":"Waqt ka khayal","caption":"Waqt ki pabandi karein.","actions":["Pehle se tay karein.","Waqt par aayein.","Der ho to batayein."],"cta":"Aaj kya badlein?","hashtags":["#Waqt","#Aadat","#Amal"]}
        self.q={"id":"FIXTURE-Q","attribution":"Fixture translator","version":"v1","source_url":"https://example.invalid/q","source_notice":"FIXTURE RAW NOTICE Q"}
        self.h={"id":"FIXTURE-H","reference":"Fixture reference","canonical_id":"fixture:1","attribution":"Fixture provider","version":"v2","source_url":"https://example.invalid/h","source_notice":"FIXTURE RAW NOTICE H"}
    def test_readable_order_and_exact_credits(self):
        c=format_reader_caption(self.w,self.q,self.h)
        self.assertEqual(c, "Waqt ki pabandi karein.\n\nQuran FIXTURE-Q | Fixture reference")
    def test_unsupported_caption_is_rejected(self):
        for message in ("X"*451, "#Waqt ki pabandi", "＃Waqt", "Aaj kya badlein?"):
            with self.subTest(message=message), self.assertRaises(ValueError):
                format_reader_caption({**self.w,"caption":message},self.q,self.h)
    def test_verified_collection_reference_checks_collection_number_and_ayah(self):
        self.assertEqual(verified_collection_reference("bukhari:1", "Sahih Al-Bukhari 1", "98:5"), "Sahih Al-Bukhari 1")
        self.assertEqual(verified_collection_reference("sahih-muslim:1678", "Sahih Muslim 1678", "99:8"), "Sahih Muslim 1678")
        for cid, ref, ayah in (
            ("bukhari:1", "Sahih Muslim 1", "98:5"),
            ("bukhari:1", "Sahih Al-Bukhari 11", "98:5"),
            ("muslim:2865", "HadeethEnc 5497", "31:18"),
            ("sahih-muslim:1678", "Line1\nLine2 1678 Muslim", "99:8"),
            ("bukhari:1", "Sahih Al-Bukhari 1", "115:1"),
        ):
            with self.subTest(cid=cid, ref=ref, ayah=ayah), self.assertRaises(ValueError):
                verified_collection_reference(cid, ref, ayah)
