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
        fetch = lambda base, token, mid: {
            "id": mid,
            "media_type": "CAROUSEL_ALBUM",
            "media_product_type": "FEED",
            "timestamp": "2026-12-08T04:07:24+0000",
            "children": {"data": [{"id": str(i)} for i in range(6)]},
        }
        report = mr.reconcile(lambda sql, params=None: rows, "tok", self.cfg, fetch=fetch)
        self.assertEqual(report["published_count"], 1)
        self.assertEqual(report["matched"], 1)
        self.assertEqual(report["mismatches"], 0)
        self.assertEqual(report["posts"][0]["status"], "MATCH")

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


if __name__ == "__main__":
    unittest.main()
