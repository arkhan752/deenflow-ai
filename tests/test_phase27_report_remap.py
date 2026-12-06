import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from phase27_report_remap import config
class Remap(unittest.TestCase):
    def test_exact_report_recommendation(self):
        c=config()
        self.assertEqual(c["original_ayah_id"],"33:5")
        self.assertEqual(c["record"]["ayah_id"],"2:286")
        self.assertEqual(c["record"]["canonical_lead"],"bukhari:5269")
        self.assertFalse(c["reviewer_identity_independently_verified"])
if __name__=="__main__":unittest.main()
