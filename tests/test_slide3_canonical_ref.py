import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parents[1]
for folder in ("scripts", "topics", "editorial", "research", "visual"):
    sys.path.insert(0, str(ROOT / folder))

import phase15_review as p15
import premium
import renderer as r


class Slide3CanonicalRefTests(unittest.TestCase):
    def _long_hadith(self, reps=14):
        return {
            "id": "4560",
            "version": "v1.1.1",
            "grade": "صحیح",
            "grade_sha256": r.sha("صحیح".encode()),
            "arabic": "",
            "urdu": " ".join(["رسول اللہ ﷺ نے فرمایا کہ بندے پر اللہ کا حق یہ ہے کہ وہ اس کی عبادت کرے۔"] * reps),
            "reference": "صحیح بخاری و مسلم",
            "source_notice": "Hadith source: HadeethEnc v1.1.1",
        }

    def test_hadith_slide_title_preserves_pre_2026_12_10_and_enforces_2026_12_10_plus(self):
        base_draft = {
            "date": "2026-12-09",
            "caption_preview": "Niyyat aur ikhlas ke saath amal karein.\n\nQuran 98:5 | Sahih Al-Bukhari 6953",
            "source_metadata": {
                "ayah_id": "98:5",
                "hadith_provider_id": "4560",
                "canonical_candidate": "sahih-bukhari:6953",
            },
        }
        self.assertEqual(p15.hadith_slide_title(base_draft), "HadeethEnc 4560")

        future_draft = {**base_draft, "date": "2026-12-10"}
        self.assertEqual(
            p15.hadith_slide_title(future_draft),
            "Sahih Al-Bukhari 6953 | HadeethEnc 4560",
        )

        mismatched = {
            **future_draft,
            "caption_preview": "Niyyat aur ikhlas.\n\nQuran 98:5 | Sahih Al-Bukhari 1",
        }
        with self.assertRaises(ValueError):
            p15.hadith_slide_title(mismatched)

    def test_whole_panel_evidence_fits_canonical_title_with_hadeethenc_id(self):
        h = self._long_hadith()
        h["urdu_sha256"] = r.sha(h["urdu"].encode())
        h["reference_sha256"] = r.sha(h["reference"].encode())
        bg = Image.new("RGB", (1080, 1350), (15, 22, 20))
        im, blocks = premium.evidence(
            bg, 3, h, "Sahih Al-Bukhari 6953 | HadeethEnc 4560", "Asal hadith aur hawala parhein."
        )
        self.assertEqual(im.size, (1080, 1350))
        heading = [b for b in blocks if b["field"] == "heading"][0]
        provider = [b for b in blocks if b["field"] == "provider"][0]
        self.assertEqual(heading["text"], "Sahih Al-Bukhari 6953 | HadeethEnc 4560")
        self.assertTrue(1 <= len(heading["lines"]) <= 2)
        self.assertTrue(all(line["ink_box"][2] <= 548 for line in heading["lines"]))
        self.assertGreaterEqual(provider["lines"][0]["ink_box"][0], 680)

        tmp = Path(tempfile.mkdtemp())
        try:
            draft = {
                "date": "2026-12-10",
                "caption_preview": "Allah ki ibadat khalis niyyat se karein.\n\nQuran 98:5 | Sahih Al-Bukhari 6953",
                "writer": {
                    "status": "DRAFT",
                    "title": "Khalis Ibadat",
                    "introduction": "Har amal mein niyyat ki durustgi sab se pehle aati hai.",
                    "understanding": "Quran aur Hadith dono khalis bandagi aur ikhlas ki dawat dete hain.",
                    "actions": ["Niyyat ko khalis rakhein.", "Rozana muhasaba karein.", "Ikhlas ki dua karein."],
                    "caption": "Allah ki ibadat khalis niyyat se karein.",
                    "alt_text": ["Slide 1", "Slide 2", "Slide 3", "Slide 4", "Slide 5"],
                    "cta": "Apni niyyat aaj durust karein.",
                    "hashtags": [],
                },
                "source_metadata": {
                    "ayah_id": "98:5",
                    "hadith_provider_id": "4560",
                    "canonical_candidate": "sahih-bukhari:6953",
                },
            }
            q = {
                "id": "98:5",
                "version": "ur_junagarhi",
                "attribution": "Tanzil Project / QuranEnc",
                "footnotes": "",
                "source_notice": "Quran source: Tanzil & QuranEnc ur_junagarhi",
                "arabic": "وَمَا أُمِرُوا إِلَّا لِيَعْبُدُوا اللَّهَ",
                "arabic_sha256": r.sha("وَمَا أُمِرُوا إِلَّا لِيَعْبُدُوا اللَّهَ".encode()),
                "urdu": "اور انہیں صرف یہی حکم دیا گیا کہ اللہ کی عبادت کریں۔",
                "urdu_sha256": r.sha("اور انہیں صرف یہی حکم دیا گیا کہ اللہ کی عبادت کریں۔".encode()),
            }
            imgs = None
            real_tt = ImageFont.truetype
            def fallback_tt(font, size=10, *args, **kwargs):
                if isinstance(font, (str, Path)) and Path(font).is_file():
                    return real_tt(str(font), size, *args, **kwargs)
                win_font = Path(r"C:\Windows\Fonts\arial.ttf")
                return real_tt(str(win_font), size, *args, **kwargs) if win_font.is_file() else real_tt(font, size, *args, **kwargs)
            with mock.patch("notice_slide.ImageFont.truetype", side_effect=fallback_tt), mock.patch.object(
                p15.premium, "evidence", wraps=p15.premium.evidence
            ) as spy:
                imgs = p15.render_once(q, h, draft, {"quran": "Asal ayat parhein.", "hadith": "Asal hadith parhein."}, bg, tmp)
            self.assertEqual(len(imgs), 6)
            self.assertEqual(spy.call_args_list[1].args[3], "Sahih Al-Bukhari 6953 | HadeethEnc 4560")
            self.assertTrue((tmp / "slide-3.jpg").is_file())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
