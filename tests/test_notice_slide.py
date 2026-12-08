"""Layout tests for Slide 6 notice rendering."""
import io
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageFont
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import notice_slide


_REAL_TRUETYPE = ImageFont.truetype


def _fallback_truetype(path, size):
    p = Path(path)
    if p.is_file():
        return _REAL_TRUETYPE(str(p), size)
    for win_font in (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf"):
        if Path(win_font).is_file():
            return _REAL_TRUETYPE(win_font, size)
    return ImageFont.load_default()


class NoticeSlideTests(unittest.TestCase):
    def test_renders_word_wrapped_notices_without_splitting_words(self):
        sample = (
            "QuranEnc.com\n"
            "HadeethEnc.com v1.36.0\n\n"
            "# This translation of Quranic meanings is licensed under version 1.1.3 and must remain verbatim.\n"
            "#==================================================================================================\n"
            "Tanzil.net 1.1"
        )
        drawn_lines = []
        real_draw = notice_slide.ImageDraw.Draw

        def spy_draw(im):
            d = real_draw(im)
            orig_text = d.text

            def capture(xy, text, *a, **kw):
                drawn_lines.append(text)
                return orig_text(xy, text, *a, **kw)

            d.text = capture
            return d

        with patch.object(notice_slide.ImageFont, "truetype", side_effect=_fallback_truetype), \
             patch.object(notice_slide.ImageDraw, "Draw", side_effect=spy_draw):
            raw = notice_slide.render_notice_slide(sample)

        with Image.open(io.BytesIO(raw)) as im:
            self.assertEqual(im.format, "JPEG")
            self.assertEqual(im.size, (1080, 1350))
        joined = "\n".join(drawn_lines)
        self.assertIn("version 1.1.3", joined)
        self.assertNotIn("versio\nn", joined)
        rule_lines = [line for line in drawn_lines if line.startswith("#=")]
        self.assertEqual(len(rule_lines), 1)
        self.assertEqual(set(rule_lines[0][1:]), {"="})


if __name__ == "__main__":
    unittest.main()
