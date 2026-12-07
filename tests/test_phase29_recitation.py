import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase29_direct_approval as direct
import phase29_recitation as recitation


class CitedRecitation(unittest.TestCase):
    # Fictional text avoids manufacturing a quotation attributed to scripture.
    text="كلمات افتراضية في سجل اختبار محلي"
    chapters={"اختبار": 1}
    verses={(1,2):text}

    def match(self, narration):
        return recitation.cited_ayah(narration,self.chapters,self.verses)

    def test_exact_recitation_uses_printed_chapter_and_verse(self):
        self.assertEqual(self.match("ثم قرأ: «{"+self.text+"}[اختبار: ٢]»"),"1:2")

    def test_wrong_chapter_number_text_or_context_yields_no_pair(self):
        for fragment in ["{"+self.text+"}[اختبار: 2]","قرأ {"+self.text+"}[اختبار: 3]",
                         "قرأ {"+self.text+"}[مجهول: 2]","قرأ {"+self.text[:-4]+"}[اختبار: 2]",
                         "قرأ {"+self.text+"﴾[اختبار: 2]"]:
            self.assertIsNone(self.match(fragment))
        item="قرأ {"+self.text+"}[اختبار: 2]"
        self.assertIsNone(self.match(item+" "+item))

    def test_source_method_cannot_be_used_for_another_topic(self):
        c={"topic_id":"ibadat-04","ayah_id":"1:2","hadith_provider_id":"99","discovery_method":recitation.BASIS}
        self.assertTrue(direct.eligible(c))
        self.assertFalse(direct.eligible({**c,"topic_id":"akhlaq-01"}))
        self.assertFalse(direct.eligible({**c,"discovery_method":"other"}))
