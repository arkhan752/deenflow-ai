import sqlite3,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase10_container_probe import run,SmokeError
class Probe(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:");self.db.row_factory=sqlite3.Row
        self.db.executescript((ROOT/"db/migrations/0001_initial.sql").read_text())
        self.q=lambda sql,params=None:[dict(r) for r in self.db.execute(sql,params or [])]
        self.manifest={"kind":"SYNTHETIC","publishable":False,"status":"DRY_RUN","source_ids":["FIXTURE-Q","FIXTURE-H"],"slides":[{"position":i,"url":"fixture"+str(i)} for i in range(1,6)]}
        self.calls=[];self.n=0
    def tearDown(self):self.db.close()
    def graph(self,method,path,params):
        self.calls.append((method,path))
        if path=="123":return {"id":"123","username":"fixture"}
        if path.endswith("content_publishing_limit"):return {"data":[{"quota_usage":0,"config":{"quota_total":100}}]}
        if method=="POST":self.n+=1;return {"id":str(200+self.n)}
        return {"status_code":"FINISHED"}
    def test_probe_and_replay(self):
        run(self.q,self.graph,self.manifest,"123",lambda _:None)
        self.assertEqual(self.n,6)
        self.assertFalse(any("media_publish" in p for _,p in self.calls))
        with self.assertRaises(SmokeError):run(self.q,self.graph,self.manifest,"123",lambda _:None)
        self.assertEqual(self.n,6)
    def test_no_publishable_fixture(self):
        self.manifest["publishable"]=True
        with self.assertRaises(SmokeError):run(self.q,self.graph,self.manifest,"123")
        self.assertEqual(self.calls,[])
if __name__=="__main__":unittest.main()
