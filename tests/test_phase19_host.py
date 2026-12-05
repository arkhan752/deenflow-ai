import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase19_host as p
class Hosting(unittest.TestCase):
    def test_review_manifest_is_not_publishable(self):
        c={"draft_sha256":"a"*64,"caption_sha256":"b"*64,"slides":[{"position":i,"sha256":"c"*64,"dimensions":[1080,1350]} for i in range(1,6)]}
        m=p.manifest({},c,"fixture <script>")
        self.assertFalse(m["publishable"]);self.assertNotEqual(m["status"],"READY")
        self.assertEqual(len(m["slides"]),5)
        self.assertIn(b"fixture &lt;script&gt;",p.page(m))
        self.assertNotIn(b"fixture <script>",p.page(m))
    def test_scope(self):
        self.assertFalse(p.CFG["production_authorized"]);self.assertFalse(p.CFG["regeneration"])
if __name__=="__main__":unittest.main()
