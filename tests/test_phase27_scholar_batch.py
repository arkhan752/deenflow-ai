import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from phase27_scholar_batch import page_refs,config
class ScholarBatch(unittest.TestCase):
    def test_exact_label(self):
        self.assertEqual(page_refs("<p>[صحيح] - [صحيح <b>مسلم</b>: 2589]</p>".encode()),{"muslim:2589"})
    def test_script_excluded(self):
        self.assertEqual(page_refs("<script>صحيح مسلم: 2589</script><p>2589</p>".encode()),set())
    def test_report_counts(self):
        rows=config()["records"]
        self.assertEqual([sum(x["tier"]==n for x in rows) for n in (1,2,3)],[15,4,3])
        self.assertEqual(len({x["lead_id"] for x in rows}),22)
        self.assertTrue(all(x["scholar_guardrails"] for x in rows if x["tier"]!=3))
if __name__=="__main__":unittest.main()
