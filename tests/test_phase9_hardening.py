"""Phase 9 hardening tests, isolated SQLite; no cloud inference."""
import datetime as dt,sqlite3,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase9_budget import claim
from phase9_archive import immutable_write
from phase9_daily import SmokeError
class Hardening(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:");self.db.row_factory=sqlite3.Row
        self.db.executescript((ROOT/"db/migrations/0001_initial.sql").read_text())
        self.query=lambda sql,params=None:[dict(r) for r in self.db.execute(sql,params or [])]
        self.now=dt.datetime(2026,12,4,13,17,tzinfo=dt.timezone.utc)
    def tearDown(self):self.db.close()
    def budget(self,ticket,role="image",upper=100,remain=1000,**kwargs):
        args=dict(ticket=ticket,post_date="2026-12-05",role=role,utc_day="2026-12-04",upper_neurons=upper,remaining_neurons=remain,confirmed_at=self.now,now=self.now,free_confirmed=True)
        args.update(kwargs)
        return claim(self.query,**args)
    def test_three_image_attempts_across_runs(self):
        for i in range(3):self.assertTrue(self.budget("r"+str(i))["admitted"])
        with self.assertRaises(SmokeError):self.budget("r3")
    def test_ticket_replay_denied(self):
        self.budget("same")
        with self.assertRaises(SmokeError):self.budget("same")
    def test_daily_combined_cap(self):
        self.budget("a","writer",600,1000)
        with self.assertRaises(SmokeError):self.budget("b","critic",401,1000)
        self.assertTrue(self.budget("c","critic",400,1000)["admitted"])
    def test_stale_unknown_and_paid_hold(self):
        for kw in ({"free_confirmed":False},{"confirmed_at":self.now-dt.timedelta(minutes=6)},{"remaining_neurons":0},{"utc_day":"2026-12-03"}):
            with self.assertRaises(SmokeError):self.budget("x",**kw)
    def test_archive_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a"/"test.jpg"
            immutable_write(p,b"fixture");immutable_write(p,b"fixture")
            with self.assertRaises(SmokeError):immutable_write(p,b"changed")
            self.assertEqual(p.read_bytes(),b"fixture")
if __name__=="__main__":unittest.main(verbosity=2)
