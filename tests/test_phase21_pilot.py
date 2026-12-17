import os,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase21_pilot as p
class PilotEntry(unittest.TestCase):
    def run_main(self,env):
        with patch.dict("os.environ",env,clear=False),patch.object(p,"secret",return_value="tok"),patch.object(p,"find_db",return_value="db"),patch.object(p,"remote",side_effect=lambda *a,**kw:[]),patch.object(p,"history_status",return_value={}),patch.object(p,"verify",return_value=(None,{})),patch.object(p,"allowed_window",return_value=True):
            return p.main()
    def test_preflight_not_ready_is_expected_skip(self):
        env={"PILOT_LIVE_REQUEST":"false","PILOT_PREFLIGHT_TODAY":"true","PILOT_STATUS_ONLY":"false","PILOT_WARMUP":"false","PILOT_RELEASE_DATE":""}
        self.assertIsNone(self.run_main(env))
    def test_live_not_ready_still_raises(self):
        env={"PILOT_LIVE_REQUEST":"true","PILOT_PREFLIGHT_TODAY":"false","PILOT_STATUS_ONLY":"false","PILOT_WARMUP":"false","PILOT_RELEASE_DATE":""}
        with self.assertRaisesRegex(p.SmokeError,"TODAY_NOT_READY"):
            self.run_main(env)
    def test_stale_dispatch_date_is_expected_skip(self):
        env={"PILOT_LIVE_REQUEST":"true","PILOT_PREFLIGHT_TODAY":"false","PILOT_STATUS_ONLY":"false","PILOT_WARMUP":"false","PILOT_RELEASE_DATE":"1999-01-01"}
        self.assertIsNone(self.run_main(env))
    def test_preflight_transient_source_error_skips_with_warning(self):
        env={"PILOT_LIVE_REQUEST":"false","PILOT_PREFLIGHT_TODAY":"false","PILOT_STATUS_ONLY":"false","PILOT_WARMUP":"false","PILOT_RELEASE_DATE":""}
        with patch.dict("os.environ",env,clear=False),patch.object(p,"secret",return_value="tok"),patch.object(p,"find_db",return_value="db"),patch.object(p,"remote",side_effect=lambda *a,**kw:[]),patch.object(p,"history_status",return_value={}),patch.object(p,"verify",side_effect=p.SourceError("Official export network failure")),patch.object(p,"time") as tm:
            self.assertIsNone(p.main())
        self.assertEqual(tm.sleep.call_count,2)
    def test_preflight_integrity_source_error_still_raises(self):
        env={"PILOT_LIVE_REQUEST":"false","PILOT_PREFLIGHT_TODAY":"false","PILOT_STATUS_ONLY":"false","PILOT_WARMUP":"false","PILOT_RELEASE_DATE":""}
        with patch.dict("os.environ",env,clear=False),patch.object(p,"secret",return_value="tok"),patch.object(p,"find_db",return_value="db"),patch.object(p,"remote",side_effect=lambda *a,**kw:[]),patch.object(p,"history_status",return_value={}),patch.object(p,"verify",side_effect=p.SourceError("Quran translation exact mismatch")),patch.object(p,"time") as tm:
            with self.assertRaises(p.SourceError):
                p.main()
        tm.sleep.assert_not_called()
    def test_live_transient_source_error_retries_and_recovers(self):
        env={"PILOT_LIVE_REQUEST":"true","PILOT_PREFLIGHT_TODAY":"false","PILOT_STATUS_ONLY":"false","PILOT_WARMUP":"false","PILOT_RELEASE_DATE":""}
        with patch.dict("os.environ",env,clear=False),patch.object(p,"secret",return_value="tok"),patch.object(p,"find_db",return_value="db"),patch.object(p,"remote",side_effect=lambda *a,**kw:[{"post_id":"P1"}]),patch.object(p,"history_status",return_value={}),patch.object(p,"allowed_window",return_value=True),patch.object(p,"verify",side_effect=[p.SourceError("Official export HTTP 503"),(None,{})]),patch.object(p,"time") as tm:
            self.assertIsNone(p.main())
        tm.sleep.assert_called_once_with(1)
if __name__=="__main__":unittest.main()
