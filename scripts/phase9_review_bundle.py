"""Owner-requested encrypted review artifact only; never publishes.
Plaintext remains in an ephemeral runner directory. Archive headers are encrypted.
"""
import datetime as dt,json,os,re,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("editorial","topics","visual","research"):
    sys.path.insert(0,str(ROOT/folder))
from phase9_live_budget import build,snapshot
from phase9_daily import SmokeError
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
import content_engine as ce
import background
from PIL import Image
from phase9_private_carousel import build as render_candidate,make_caption
from verbatim_source import quran,hadith
def validate_password(password):
    if not isinstance(password,str) or not password:raise SmokeError("REVIEW_PASSWORD_MISSING")
    if not 32<=len(password)<=128:raise SmokeError("REVIEW_PASSWORD_LENGTH")
    if not all(33<=ord(ch)<=126 for ch in password):raise SmokeError("REVIEW_PASSWORD_CHARACTERS")
    if len(set(password))<12:raise SmokeError("REVIEW_PASSWORD_DIVERSITY")
    return password
def encrypt(directory,destination,password):
    validate_password(password)
    destination=Path(destination).resolve()
    if destination.exists():raise SmokeError("REVIEW_OUTPUT_EXISTS")
    for args in (["7z","a","-t7z","-mhe=on","-p"+password,str(destination),"."] ,["7z","t","-p"+password,str(destination)]):
        result=subprocess.run(args,cwd=directory,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        if result.returncode:raise SmokeError("REVIEW_ENCRYPTION_FAILED")
    if not destination.is_file():raise SmokeError("REVIEW_ARCHIVE_MISSING")
def main():
    pw=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
    print("REVIEW_PASSWORD_PREFLIGHT_PASS",flush=True)
    if os.environ.get("CONFIRM_PRIVATE_REVIEW")!="true" or os.environ.get("FREE_PLAN_CONFIRMED")!="true":raise SmokeError("OWNER_CONFIRMATION_REQUIRED")
    c=json.loads((ROOT/"config/automation_config.json").read_text())
    if c["mode"]!="DRY_RUN" or c["production_publishing_enabled"]:raise SmokeError("DRY_RUN_REQUIRED")
    dest=ROOT/"review-encrypted.7z"
    if dest.exists():raise SmokeError("REVIEW_OUTPUT_EXISTS")
    q,h=quran(2,153),hadith("3298")
    print("REVIEW_SOURCE_PREFLIGHT_PASS",flush=True)
    draft=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
    date=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30))).date().isoformat()
    db_token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(db_token)
    query=lambda sql,params=None:remote(db,db_token,sql,params)
    # Check outstanding admissions before consuming the revision lock.
    current=snapshot()
    day=current["confirmed_at"].astimezone(dt.timezone.utc).date().isoformat()
    used=query("SELECT COALESCE(SUM(json_extract(detail,'$.upper_neurons')),0) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.utc_day')=?",[day])[0]["n"]
    if type(used) is not int or used<0 or current["remaining_neurons"]-used<1000:raise SmokeError("INSUFFICIENT_HEADROOM")
    print("REVIEW_BUDGET_PREFLIGHT_PASS",flush=True)
    if query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_REVIEW_BUNDLE' AND run_id LIKE 'PRIVATE-REVIEW-PREMIUM-V1-%' AND outcome='COMPLETE'")[0]["n"]:raise SmokeError("REVIEW_ALREADY_COMPLETE")
    key="PRIVATE-REVIEW-PREMIUM-V1-"+date
    # Explicit owner-requested retry of the 4 Dec pre-inference budget hold.
    # No retry of an admitted/uncertain inference; verify the recorded count
    # and absence of any additional image ticket before using a distinct lock.
    if date=="2026-12-04":
        previous=query("SELECT outcome FROM execution_logs WHERE stage='PHASE9_REVIEW_BUNDLE' AND run_id=?",[key])
        if previous==[{"outcome":"STARTED"}]:
            attempts=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? AND json_extract(detail,'$.role')='image'",[date])[0]["n"]
            if attempts!=2:raise SmokeError("REVIEW_RETRY_UNCERTAIN")
            key+="-budgetfix"
    receipt=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'PHASE9_REVIEW_BUNDLE','STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE9_REVIEW_BUNDLE') RETURNING run_id",[key,date,key])
    if receipt!=[{"run_id":key}]:raise SmokeError("REVIEW_ALREADY_ATTEMPTED")
    print("REVIEW_DURABLE_ADMISSION_PASS",flush=True)
    with tempfile.TemporaryDirectory() as t:
        path=Path(t);private=path/"review";private.mkdir(mode=0o700)
        bgpath=path/"background"
        background.generate(bgpath,topic_id="ibadat-06",budget=build(query,date))
        with Image.open(bgpath/"background.jpg") as im:
            result=render_candidate(q,h,draft,background=im.convert("RGB"),collect=lambda n,b:(private/f"slide-{n}.jpg").write_bytes(b))
        (private/"caption.txt").write_text(make_caption(q,h,ce.validate_writer(draft["writer"])),encoding="utf-8")
        (private/"review.json").write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2),encoding="utf-8")
        (private/"review-instructions.md").write_text((ROOT/"docs/first-supervised-review-packet.md").read_text(),encoding="utf-8")
        encrypt(private,dest,pw)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE9_REVIEW_BUNDLE','COMPLETE',?)",[key,"Encrypted private review only"])
    print("ENCRYPTED_REVIEW_BUNDLE_PASS: five slides, caption, hashes; no approval or publication")
if __name__=="__main__":
    try:main()
    except SmokeError as e:
        safe={"REVIEW_PASSWORD_MISSING","REVIEW_PASSWORD_LENGTH","REVIEW_PASSWORD_CHARACTERS","REVIEW_PASSWORD_DIVERSITY","REVIEW_OUTPUT_EXISTS","REVIEW_ENCRYPTION_FAILED","REVIEW_ARCHIVE_MISSING","OWNER_CONFIRMATION_REQUIRED","DRY_RUN_REQUIRED","INSUFFICIENT_HEADROOM","REVIEW_ALREADY_ATTEMPTED","REVIEW_ALREADY_COMPLETE","REVIEW_RETRY_UNCERTAIN"}
        sys.exit(str(e) if str(e) in safe else "ENCRYPTED_REVIEW_BUNDLE_HOLD: inspect last safe stage")
    except Exception:sys.exit("ENCRYPTED_REVIEW_BUNDLE_HOLD: inspect last safe stage")
