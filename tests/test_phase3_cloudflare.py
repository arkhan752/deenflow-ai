"""Offline tests; all credentials and responses below are synthetic."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import phase3_cloudflare as cf

class CloudTests(unittest.TestCase):
    def test_id_valid(self):
        with patch.dict(os.environ, {"CLOUDFLARE_ACCOUNT_ID": "a"*32}, clear=True):
            self.assertEqual(cf.account_id(), "a"*32)
    def test_id_wrong_format(self):
        for v in ("wrong", "https://example.invalid", "z"*32, "a"*36):
            with patch.dict(os.environ, {"CLOUDFLARE_ACCOUNT_ID":v}, clear=True):
                with self.assertRaisesRegex(cf.SmokeError, "32 hexadecimal"):
                    cf.account_id()
    def test_preflight_missing_token(self):
        with patch.dict(os.environ, {"CLOUDFLARE_ACCOUNT_ID":"a"*32}, clear=True):
            with self.assertRaisesRegex(cf.SmokeError, "CLOUDFLARE_API_TOKEN"):
                cf.preflight()
    def test_preflight_no_network(self):
        with patch.dict(os.environ, {"CLOUDFLARE_ACCOUNT_ID":"a"*32,"CLOUDFLARE_API_TOKEN":"fixture","CLOUDFLARE_D1_API_TOKEN":"fixture"}, clear=True), patch.object(cf, "api") as api:
            cf.preflight()
            api.assert_not_called()
    def test_response_variants(self):
        self.assertEqual(cf.text_response({"response":"ok"}),"ok")
        self.assertEqual(cf.text_response({"choices":[{"message":{"content":"ok"}}]}),"ok")
        self.assertIsNone(cf.text_response({"response":""}))
    def test_ai_request_shapes(self):
        with patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN":"fixture"}, clear=True), patch.object(cf,"api",side_effect=[{"choices":[{"message":{"content":"ok"}}]},{"response":"ok"},{"image":"/9j/AA=="}]) as api:
            cf.ai_test()
            self.assertEqual(api.call_count,3)
            self.assertIn("messages",api.call_args_list[0].args[3])
            self.assertIn("steps",api.call_args_list[2].args[3])
if __name__ == "__main__":
    unittest.main()
