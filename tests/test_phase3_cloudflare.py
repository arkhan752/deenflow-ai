"""Offline tests; all credentials and responses below are synthetic."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import phase3_cloudflare as cf
import phase3_deploy_worker as deploy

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
class WorkerDeploymentTests(unittest.TestCase):
    def test_subdomain_404_specific_diagnostic(self):
        with patch.object(deploy,"api",side_effect=cf.SmokeError("Cloudflare HTTP 404; inspect permissions")):
            with self.assertRaisesRegex(cf.SmokeError,"subdomain lookup returned HTTP 404"):
                deploy.worker_api("account subdomain lookup","/workers/subdomain","fixture")
    def test_list_404_is_distinct(self):
        with patch.object(deploy,"api",side_effect=cf.SmokeError("Cloudflare HTTP 404; inspect permissions")):
            with self.assertRaisesRegex(cf.SmokeError,"list existing Worker scripts failed"):
                deploy.worker_api("list existing Worker scripts","/workers/scripts","fixture")
    def test_public_health_propagation_retry(self):
        expected={"service":deploy.NAME,"mode":"DRY_RUN","publishing":False}
        with patch.object(deploy,"probe",side_effect=[cf.SmokeError("404"),expected]) as probe, patch.object(deploy.time,"sleep"):
            deploy.verify_health("https://example.invalid")
            self.assertEqual(probe.call_count,2)
            for call in probe.call_args_list:
                self.assertEqual(call.args,("https://example.invalid","/health",200))

class WorkerRecoveryTests(unittest.TestCase):
    def test_raw_code_match(self):
        self.assertTrue(deploy.match_script(b"code", "application/javascript", b"code"))
        self.assertFalse(deploy.match_script(b"other", "application/javascript", b"code"))
    def test_multipart_code_match(self):
        raw=b'--test\r\nContent-Type: application/javascript+module\r\nContent-Disposition: form-data; name="index.mjs"\r\n\r\ncode\r\n--test--\r\n'
        self.assertTrue(deploy.match_script(raw, "multipart/form-data; boundary=test", b"code"))
        self.assertFalse(deploy.match_script(raw, "multipart/form-data; boundary=test", b"other"))
    def test_existing_worker_never_uploads(self):
        import os
        from unittest.mock import patch
        env={"FREE_PLAN_CONFIRMED":"true","VERIFY_ONLY":"true","CLOUDFLARE_WORKER_API_TOKEN":"fixture","INTERNAL_APP_SECRET":"x"*40}
        with patch.dict(os.environ,env,clear=True), patch.object(deploy,"get_db",return_value="fixture-db"), patch.object(deploy,"worker_api",side_effect=[{"subdomain":"fixture"},[{"id":deploy.NAME}],{"enabled":True}]), patch.object(deploy,"verify_existing") as verify, patch.object(deploy,"upload") as upload, patch.object(deploy,"verify_health"), patch.object(deploy,"probe",side_effect=[{},{"database":"READY","publishing":False},{},{}]):
            deploy.main()
            verify.assert_called_once_with("fixture","fixture-db")
            upload.assert_not_called()
    def test_verify_only_missing_worker_never_creates(self):
        import os
        env={"FREE_PLAN_CONFIRMED":"true","VERIFY_ONLY":"true","CLOUDFLARE_WORKER_API_TOKEN":"fixture","INTERNAL_APP_SECRET":"x"*40}
        with patch.dict(os.environ,env,clear=True), patch.object(deploy,"get_db",return_value="fixture-db"), patch.object(deploy,"worker_api",side_effect=[{"subdomain":"fixture"},[]]), patch.object(deploy,"upload") as upload:
            with self.assertRaisesRegex(cf.SmokeError,"does not create"):
                deploy.main()
            upload.assert_not_called()

if __name__ == "__main__":
    unittest.main()
