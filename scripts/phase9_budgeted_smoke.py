"""One-shot live integration check with synthetic editorial inputs.
Real candidate source remains private, never sent to inference or published.
"""
import datetime as dt,json,os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("editorial","topics","visual","research"):
    sys.path.insert(0,str(ROOT/folder))
from phase9_live_budget import build,snapshot
from phase9_daily import SmokeError
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
import content_engine as ce
import editorial_ai as ai
import topic_ai
import background
from PIL import Image
from phase9_private_carousel import build as render_candidate
from verbatim_source import quran,hadith
def main():
    if os.environ.get("FREE_PLAN_CONFIRMED")!="true":raise SmokeError("FREE_PLAN_REQUIRED")
    c=json.loads((ROOT/"config/automation_config.json").read_text())
    if c["mode"]!="DRY_RUN" or c["production_publishing_enabled"]:raise SmokeError("DRY_RUN_REQUIRED")
    date=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30))).date().isoformat()
    db_token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(db_token)
    query=lambda sql,params=None:remote(db,db_token,sql,params)
    if snapshot()["remaining_neurons"]<3500:raise SmokeError("INSUFFICIENT_HEADROOM")
    key="PHASE9-BUDGETED-SMOKE-V1"
    receipt=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'PHASE9_BUDGET_SMOKE','STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE9_BUDGET_SMOKE') RETURNING run_id",[key,date,key])
    if receipt!=[{"run_id":key}]:raise SmokeError("SMOKE_ALREADY_ATTEMPTED")
    b=build(query,date)
    vec=topic_ai.embeddings(["Patience","Gratitude"],budget=b)
    if len(vec)!=2 or any(len(v)!=1024 for v in vec):raise SmokeError("EMBEDDING_DIMENSION")
    print("LIVE_BUDGET_EMBEDDING_PASS",flush=True)
    e=ce.fixture();w=ai.write(e,synthetic=True,budget=b)
    d=ce.assemble(e,w,synthetic=True)
    print("LIVE_BUDGET_WRITER_PASS",flush=True)
    verdict=ai.review(e,w,d,synthetic=True,budget=b)
    print("LIVE_BUDGET_CRITIC_RESPONSE "+verdict["status"],flush=True)
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"background"
        background.generate(path,topic_id="ibadat-06",budget=b)
        print("LIVE_BUDGET_IMAGE_PASS",flush=True)
        draft=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
        with Image.open(path/"background.jpg") as im:
            result=render_candidate(quran(2,153),hadith("3298"),draft,background=im.convert("RGB"))
        print("LIVE_BUDGET_PRIVATE_CAROUSEL "+json.dumps(result,sort_keys=True),flush=True)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE9_BUDGET_SMOKE','COMPLETE',?)",[key,"Synthetic editorial, private unapproved candidate, no publishing"])
    print("LIVE_BUDGET_SMOKE_COMPLETE: no production release")
if __name__=="__main__":
    try:main()
    except Exception:sys.exit("LIVE_BUDGET_SMOKE_HOLD: inspect completed stages; no automatic retry")
