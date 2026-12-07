import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from phase21_pilot import allowed_window, seconds_to_release


class ReleaseClockTests(unittest.TestCase):
    def test_preflight_can_start_seven_minutes_before_the_upload_window(self):
        early = dt.datetime(2026, 12, 8, 2, 23, tzinfo=dt.timezone.utc)
        self.assertEqual(seconds_to_release(early), 420)
        self.assertFalse(allowed_window(early))
        release = early + dt.timedelta(minutes=7)
        self.assertEqual(seconds_to_release(release), 0)
        self.assertTrue(allowed_window(release))
        self.assertFalse(allowed_window(release + dt.timedelta(hours=4)))
