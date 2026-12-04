import sys,unittest
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase9_review_bundle import validate_password,SmokeError
import renderer as r
class ReviewBundleTests(unittest.TestCase):
    def test_strong_symbols_supported(self):
        value="0123456789ABCDEF!@#$%^&*()_+-=xyz"
        self.assertEqual(validate_password(value),value)
    def test_password_rejects_weak_or_missing_values(self):
        for value,code in [("","MISSING"),("short","LENGTH"),("a"*40,"DIVERSITY"),("x"*31+"\n","CHARACTERS")]:
            with self.assertRaisesRegex(SmokeError,"REVIEW_PASSWORD_"+code):validate_password(value)
    def test_real_preview_uses_correct_labels(self):
        bg=Image.new("RGB",(1080,1350),"green")
        _,blocks=r.draw_slide(bg,{"position":4,"relationship_kind":"THEMATIC","text":"Sabr aur shukr ka khayal rakhein."},review_preview=True)
        texts=[b["text"] for b in blocks]
        self.assertIn("Quran",texts)
        self.assertIn("Hadith",texts)
        self.assertNotIn("Sirf azmaishi namoona",texts)
        self.assertNotIn("Pehli misaal",texts)
        with self.assertRaises(r.VisualError):r.draw_slide(bg,{"position":2},review_preview=True)
if __name__=="__main__":unittest.main()
