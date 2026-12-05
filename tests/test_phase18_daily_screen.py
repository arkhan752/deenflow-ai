import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase18_daily_screen as p
class DailyScreen(unittest.TestCase):
    def test_history_complete(self):
        with self.assertRaises(p.SmokeError):p.compare([1]*1024,[],[{"post_id":"a"}],.658876,.82)
    def test_duplicate(self):
        r={"post_id":"a","embedding_model":p.MODELS["embedding"],"embedding_json":json.dumps([1]*1024)}
        self.assertEqual(p.compare([1]*1024,[r],[{"post_id":"a"}],.658876,.82)[0]["decision"],"REJECT")
    def test_model_mismatch(self):
        r={"post_id":"a","embedding_model":"unknown","embedding_json":json.dumps([1]*1024)}
        with self.assertRaises(p.SmokeError):p.compare([1]*1024,[r],[{"post_id":"a"}],.658876,.82)
if __name__=="__main__":unittest.main()
