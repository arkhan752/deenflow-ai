import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import phase10_meta_reconcile as mr


class MetaReconcileTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / "config/publisher_config.json").read_text(encoding="utf-8"))

    def test_matches_published_posts_and_slide_counts(self):
        rows = [
            {
                "post_id": "SUPERVISED-2026-12-08-IMAN-09",
                "publish_date": "2026-12-08",
                "state": "PUBLISHED",
                "instagram_media_id": "18123744580980096",
                "published_at": "2026-12-08T04:07:25.134Z",
                "manifest_sha256": "a" * 64,
            }
        ]
        expected_caption = json.loads((ROOT / "site/manifest/2026-12-08.json").read_text(encoding="utf-8"))["caption"]
        fetch = lambda base, token, mid: {
            "id": mid,
            "media_type": "CAROUSEL_ALBUM",
            "media_product_type": "FEED",
            "timestamp": "2026-12-08T04:07:24+0000",
            "caption": expected_caption,
            "children": {"data": [{"id": str(i)} for i in range(6)]},
        }
        report = mr.reconcile(lambda sql, params=None: rows, "tok", self.cfg, fetch=fetch)
        self.assertEqual(report["published_count"], 1)
        self.assertEqual(report["matched"], 1)
        self.assertEqual(report["mismatches"], 0)
        self.assertEqual(report["posts"][0]["status"], "MATCH")
        self.assertTrue(report["posts"][0]["caption_ok"])
        self.assertEqual(report["posts"][0]["meta_reference_line"], "Quran 98:5 | Sahih Al-Bukhari 1")

        bad_caption = expected_caption.replace("Sahih Al-Bukhari 1", "Sahih Muslim 999")
        bad_fetch = lambda base, token, mid: {
            "id": mid,
            "media_type": "CAROUSEL_ALBUM",
            "media_product_type": "FEED",
            "timestamp": "2026-12-08T04:07:24+0000",
            "caption": bad_caption,
            "children": {"data": [{"id": str(i)} for i in range(6)]},
        }
        cap_mismatch = mr.reconcile(lambda sql, params=None: rows, "tok", self.cfg, fetch=bad_fetch)
        self.assertEqual(cap_mismatch["mismatches"], 1)
        self.assertEqual(cap_mismatch["posts"][0]["status"], "MISMATCH")
        self.assertFalse(cap_mismatch["posts"][0]["caption_ok"])
        self.assertEqual(cap_mismatch["posts"][0]["meta_reference_line"], "Quran 98:5 | Sahih Muslim 999")

    def test_flags_slide_count_or_missing_media_mismatch(self):
        rows = [
            {
                "post_id": "SUPERVISED-2026-12-08-IMAN-09",
                "publish_date": "2026-12-08",
                "state": "PUBLISHED",
                "instagram_media_id": "18123744580980096",
                "published_at": "2026-12-08T04:07:25.134Z",
                "manifest_sha256": "a" * 64,
            }
        ]
        fetch = lambda base, token, mid: {
            "id": mid,
            "media_type": "CAROUSEL_ALBUM",
            "media_product_type": "FEED",
            "timestamp": "2026-12-08T04:07:24+0000",
            "children": {"data": [{"id": "1"}]},
        }
        report = mr.reconcile(lambda sql, params=None: rows, "tok", self.cfg, fetch=fetch)
        self.assertEqual(report["mismatches"], 1)
        self.assertEqual(report["posts"][0]["status"], "MISMATCH")

        def fail_fetch(*args):
            raise ValueError("META_RECONCILE_HTTP_404_CODE_100_SUBCODE_UNKNOWN")

        err_report = mr.reconcile(lambda sql, params=None: rows, "tok", self.cfg, fetch=fail_fetch)
        self.assertEqual(err_report["mismatches"], 1)
        self.assertEqual(err_report["posts"][0]["status"], "ERROR")

    def test_accepts_only_audited_historical_caption_baselines(self):
        rows = [
            {
                "post_id": "SUPERVISED-2026-12-08-IMAN-09",
                "publish_date": "2026-12-08",
                "state": "PUBLISHED",
                "instagram_media_id": "18123744580980096",
                "published_at": "2026-12-08T04:07:25.134Z",
                "manifest_sha256": "a" * 64,
            }
        ]
        orig_sha = mr._sha256_hex
        orig_manifest = mr._expected_manifest
        audited_sha = "27a02427107db678fea5dbe83404e614b2f06ea45dd2e08fb5077a020e04f903"
        try:
            mr._sha256_hex = lambda text: audited_sha if text == "live-6953" else orig_sha(text)
            mr._expected_manifest = lambda date: {"slides": 6, "caption": "Expected caption\n\nQuran 2:83 | Sahih Al-Bukhari 1"} if date == "2026-12-09" else orig_manifest(date)
            fetch = lambda base, token, mid: {
                "id": mid,
                "media_type": "CAROUSEL_ALBUM",
                "media_product_type": "FEED",
                "timestamp": "2026-12-08T04:07:24+0000",
                "caption": "live-6953",
                "children": {"data": [{"id": str(i)} for i in range(6)]},
            }
            report = mr.reconcile(lambda sql, params=None: rows, "tok", self.cfg, fetch=fetch)
            self.assertEqual(report["mismatches"], 0)
            self.assertEqual(report["matched"], 1)
            self.assertEqual(report["posts"][0]["status"], "MATCH_BASELINE_CAPTION")
            self.assertFalse(report["posts"][0]["caption_ok"])
            self.assertEqual(
                report["posts"][0]["caption_baseline_note"],
                "OWNER_ACKNOWLEDGED_BUKHARI_6953_VS_1_HADEETHENC_4560_PRE_2026_12_09",
            )

            future_rows = [{**rows[0], "publish_date": "2026-12-09", "post_id": "SUPERVISED-2026-12-09-AKHLAQ-06"}]
            future_report = mr.reconcile(lambda sql, params=None: future_rows, "tok", self.cfg, fetch=fetch)
            self.assertEqual(future_report["mismatches"], 1)
            self.assertEqual(future_report["posts"][0]["status"], "MISMATCH")
        finally:
            mr._sha256_hex = orig_sha
            mr._expected_manifest = orig_manifest


if __name__ == "__main__":
    unittest.main()
