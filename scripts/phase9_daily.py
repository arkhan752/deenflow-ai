"""Phase 9 fail-closed daily planning and isolated synthetic deployment.
No real evidence generation, external AI calls or production reservation."""
import argparse,datetime as dt,json,os,re,shutil,sqlite3,sys,time
import urllib.request,urllib.error
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
for folder in ("scripts","topics"):
    sys.path.insert(0,str(ROOT/folder))
from phase3_cloudflare import account_id,secret,SmokeError
from phase6_seed_d1 import find_db,remote,objects,statements,SQL_OBJECTS,expected_objects
from phase6_registry_plan import history
from topic_engine import load_library,select_daily,digest
import hashlib
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def config():
    c=json.loads((ROOT/"config/automation_config.json").read_text())
    m=json.loads((ROOT/"config/master_rules.json").read_text())
    if c["mode"]!="DRY_RUN" or any(c[x] is not False for x in ("automatic_ai_enabled","production_reservation_enabled","production_publishing_enabled")) or m["publishing"]["enabled"] is not False or m["publishing"]["mode"]!="DRY_RUN":
        raise SmokeError("Phase 9 dry-run policy changed; explicit integration required")
    return c
def target_date(now):
    if now.tzinfo is None:raise SmokeError("Timezone-aware clock required")
    return (now.astimezone(ZoneInfo("Asia/Kolkata")).date()+dt.timedelta(days=1)).isoformat()
def preparation_date(query,now,default,*,release_only=False):
    # Prioritize a missing current release on an established production account.
    # Never insert an earlier reservation behind a newer history snapshot.
    local=now.astimezone(ZoneInfo("Asia/Kolkata"))
    # Keep the 10:30 generation cutoff. Only an already screened release
    # may resume until 11:45, leaving 15 minutes before the live cutoff.
    minute=local.hour*60+local.minute
    if minute>=705 or (minute>=630 and not release_only):
        return default
    today=local.date().isoformat()
    pending=query("""SELECT 1 WHERE
        (EXISTS (SELECT 1 FROM execution_logs WHERE stage='PHASE14_PRIVATE_GENERATION'
                 AND outcome='DRAFT_REVIEW_REQUIRED' AND json_extract(detail,'$.date')=?)
         OR EXISTS (SELECT 1 FROM posts WHERE state='PUBLISHED'))
        AND NOT EXISTS (SELECT 1 FROM posts WHERE publish_date>=?
                        OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN')) LIMIT 1""",[today,today])
    if pending and minute>=630:
        pending=query("""SELECT 1 FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC'
            AND outcome='SCREEN_PASS' AND json_extract(detail,'$.date')=? LIMIT 1""",[today])
    return today if pending else default

def date_ok(value):
    try:return dt.date.fromisoformat(value).isoformat()==value
    except (TypeError,ValueError):return False
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def get(url,limit,token=None):
    headers={"User-Agent":"DeenFlow-Phase9/1.0","Accept":"*/*"}
    if token:headers["Authorization"]="Bearer "+token
    try:
        with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,headers=headers),timeout=20) as r:
            raw=r.read(limit+1)
            if r.status!=200 or len(raw)>limit or r.url!=url:raise SmokeError("HTTP response failed validation")
            return raw,r.headers.get_content_type()
    except (urllib.error.URLError,TimeoutError):raise SmokeError("Bounded HTTPS request failed") from None
def worker_check(c):
    account_id();secret("CLOUDFLARE_API_TOKEN")
    token=secret("INTERNAL_APP_SECRET")
    if not 32<=len(token)<=512:raise SmokeError("Invalid internal secret length")
    url=os.environ.get("WORKER_URL","").strip().rstrip("/")
    if url and url!=c["worker_url"]:raise SmokeError("Configured WORKER_URL differs from verified Worker")
    url=c["worker_url"]
    def fetch(path,auth=False):
        raw,_=get(url+path,1024*1024,token if auth else None)
        try:return json.loads(raw)
        except ValueError:raise SmokeError("Worker returned invalid JSON") from None
    health=fetch("/health");status=fetch("/internal/status",True)
    if health.get("mode")!="DRY_RUN" or health.get("publishing") is not False or status.get("database")!="READY" or status.get("reservations") is not False or status.get("publishing") is not False:
        raise SmokeError("Worker safety status mismatch")
    refs={}
    for kind in ("ayah","hadith"):
        ids=[];after=""
        for _ in range(51):
            # IDs use Worker safeID alphabet; quote to avoid query injection.
            from urllib.parse import quote
            row=fetch("/internal/history?kind="+kind+"&limit=200&after="+quote(after,safe=""),True)
            page=row.get("ids")
            if row.get("kind")!=kind or not isinstance(page,list) or any(not isinstance(x,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",x) for x in page) or page!=sorted(set(page)) or any(x<=after for x in page):raise SmokeError("Invalid Worker history page")
            ids.extend(page)
            nxt=row.get("next_after")
            if nxt is None:break
            if not page or nxt!=page[-1]:raise SmokeError("Worker cursor mismatch")
            after=nxt
        else:raise SmokeError("Worker history exceeds bounded page limit")
        refs[kind]=ids
    print("PHASE9_SECRETS_WORKER_PASS: account and token presence; authenticated Worker status and reference history verified; WORKER_URL "+("secret matched" if os.environ.get("WORKER_URL","").strip() else "using pinned verified URL"))
    return refs
def expected():
    with sqlite3.connect(":memory:") as db:
        for p in sorted((ROOT/"db/migrations").glob("*.sql")):db.executescript(p.read_text())
        db.row_factory=sqlite3.Row
        return objects(db.execute(SQL_OBJECTS).fetchall())
def migrate(query):
    before=expected_objects(True);after=expected()
    actual=objects(query(SQL_OBJECTS))
    if any(actual.get(k)!=v for k,v in before.items()) or any(after.get(k)!=v for k,v in actual.items()):raise SmokeError("Existing D1 schema differs; no reset")
    for stmt in statements(ROOT/"db/migrations/0004_daily_automation.sql"):query(stmt)
    if objects(query(SQL_OBJECTS))!=after:raise SmokeError("Phase 9 schema readback mismatch")
    print("PHASE9_D1_SCHEMA_PASS")
def plan(query,refs,run_id,git_sha,now,*,eligible_topic_ids=None,resume_current=False):
    if not re.fullmatch(r"[0-9]+-[0-9]+",run_id) or not re.fullmatch("[0-9a-f]{40}",git_sha):raise SmokeError("Invalid GitHub run metadata")
    c=config();date=target_date(now)
    if resume_current:
        date=preparation_date(query,now,date)
        if date==target_date(now):raise SmokeError("CURRENT_SLOT_CHANGED")
    # No production planning if an uncertain publishing event is outstanding.
    uncertain=query("SELECT COUNT(*) AS n FROM posts WHERE state='PUBLISH_UNCERTAIN'")[0]["n"]
    for kind,table,col in (("ayah","used_ayahs","ayah_id"),("hadith","used_hadiths","canonical_id")):
        dbrefs=[r["id"] for r in query(f"SELECT {col} AS id FROM {table} ORDER BY {col} LIMIT 10201")]
        if dbrefs!=refs[kind]:raise SmokeError("Worker and D1 reference history mismatch")
    lib=load_library();actual=query("SELECT t.topic_id,t.title,t.category,t.enabled,c.concept_id,c.research_objective FROM topics t JOIN topic_concepts c ON t.topic_id=c.topic_id ORDER BY t.topic_id")
    byid={x["topic_id"]:x for x in lib}
    if len(actual)!=len(lib):raise SmokeError("Topic library differs")
    for row in actual:
        enabled=row.pop("enabled")
        if row!=byid.get(row["topic_id"]) or enabled not in (0,1):raise SmokeError("Topic metadata differs")
        row["enabled"]=bool(enabled) and (eligible_topic_ids is None or row["topic_id"] in eligible_topic_ids)
    records=history(query)
    selection=select_daily(date,actual,records,"phase9-"+date,history_complete=True)
    state="HOLD" if selection["status"]=="SELECTED" and not uncertain else "SKIP_POST"
    selected=selection.get("selected_topic",{}).get("topic_id") if state=="HOLD" else None
    report={"selection":selection,"uncertain_count":uncertain,"production_gates":{k:"HOLD" for k in c["required_production_gates"]},"ai_calls":0,"publishable":False}
    # An immutable audit, not a production reservation.
    row={"run_id":run_id,"target_date":date,"git_sha":git_sha,"mode":"DRY_RUN","topic_id":selected,"history_sha256":digest({"history":records,"refs":refs}),"gate_report_json":canonical(report),"state":state}
    cols=",".join(row)
    query("INSERT INTO daily_generation_runs("+cols+") VALUES("+",".join(["?"]*len(row))+") ON CONFLICT(run_id) DO NOTHING",list(row.values()))
    if query("SELECT "+cols+" FROM daily_generation_runs WHERE run_id=?",[run_id])!=[row]:raise SmokeError("Immutable run audit mismatch")
    print("PHASE9_DAILY_PLAN_PASS: target "+date+"; "+state+"; production gates retained; zero AI calls")
    return row
def manifest(date,review):
    if not date_ok(date) or review.get("scope")!="SYNTHETIC_PREVIEW_ONLY" or review.get("synthetic_preview_pass") is not True or review.get("publication_authorized") is not False:raise SmokeError("Unreviewed synthetic preview")
    hashes=review["slides"]
    if len(hashes)!=5 or any(not re.fullmatch("[0-9a-f]{64}",h) for h in hashes):raise SmokeError("Invalid reviewed hash list")
    base=config()["pages_base"]
    return {"schema_version":1,"kind":"SYNTHETIC","post_date":date,"status":"DRY_RUN","publishable":False,"language":"Roman Urdu; synthetic Arabic/Urdu fixtures","verification_status":"SYNTHETIC_ONLY","fixture_topic":"ibadat-10","source_ids":["FIXTURE-Q","FIXTURE-H"],"slides":[{"position":i,"url":base+"test/media/"+date+"/slide-"+str(i)+".jpg","sha256":h,"dimensions":[1080,1350]} for i,h in enumerate(hashes,1)]}
def stage(date,site):
    c=config();review=json.loads((ROOT/"config/phase8_preview_review.json").read_text());m=manifest(date,review)
    site=Path(site);shutil.copytree(ROOT/"site",site)
    preview=site/"phase8-preview";preview.mkdir(exist_ok=True)
    media=site/"test/media"/date;media.mkdir(parents=True,exist_ok=True)
    # Preserve the existing verified synthetic preview during full-site deployment.
    index,kind=get(c["pages_base"]+"phase8-preview/",65536)
    if b"PHASE8_SYNTHETIC_PREVIEW_ONLY" not in index:raise SmokeError("Existing preview marker missing")
    from phase9_archive import immutable_write
    immutable_write(preview/"index.html",index)
    for row in m["slides"]:
        name="slide-"+str(row["position"])+".jpg"
        raw,kind=get(c["pages_base"]+"phase8-preview/"+name,512000)
        if kind!="image/jpeg" or sha(raw)!=row["sha256"]:raise SmokeError("Inspected preview image changed")
        immutable_write(preview/name,raw);immutable_write(media/name,raw)
    p=site/"test/manifest";p.mkdir(parents=True,exist_ok=True);immutable_write(p/(date+".json"),(canonical(m)+"\n").encode())
    (site/".nojekyll").touch()
    print("PHASE9_STAGE_PASS: isolated dated synthetic media and manifest, existing Phase 8 preview retained")
    return m
def reserve_test(query,run_id,m):
    date=m["post_date"]
    encoded=canonical(m)+"\n";h=sha(encoded.encode())
    # Atomic date uniqueness in one D1 statement; never write production tables.
    query("INSERT INTO dry_run_reservations(target_date,run_id,manifest_sha256,manifest_json) VALUES(?,?,?,?) ON CONFLICT(target_date) DO NOTHING",[date,run_id,h,encoded])
    rows=query("SELECT target_date,manifest_sha256,manifest_json FROM dry_run_reservations WHERE target_date=?",[date])
    if rows!=[{"target_date":date,"manifest_sha256":h,"manifest_json":encoded}]:raise SmokeError("Dry-run date lock conflict")
    print("PHASE9_DRY_RESERVATION_PASS: exact manifest readback, unique test date; production reservations untouched")
def verify_hosting(date):
    c=config();m=manifest(date,json.loads((ROOT/"config/phase8_preview_review.json").read_text()))
    expected=(canonical(m)+"\n").encode()
    for i in range(4):
        try:
            raw,_=get(c["pages_base"]+"test/manifest/"+date+".json",65536)
            if raw!=expected:raise SmokeError("Public manifest differs")
            for row in m["slides"]:
                raw,kind=get(row["url"],512000)
                if kind!="image/jpeg" or sha(raw)!=row["sha256"]:raise SmokeError("Public image mismatch")
            print("PHASE9_HTTPS_PASS: five dated images and manifest verified")
            return m
        except SmokeError:
            if i==3:raise
            time.sleep(5)
def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["plan","stage","verify"]);p.add_argument("--date");p.add_argument("--site",default="_site");a=p.parse_args()
    if a.mode=="stage":
        stage(a.date,a.site);return
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    run_id=os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"]
    if a.mode=="plan":
        refs=worker_check(config());migrate(query)
        row=plan(query,refs,run_id,os.environ["GITHUB_SHA"],dt.datetime.now(dt.timezone.utc))
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("target_date="+row["target_date"]+"\nstate="+row["state"]+"\n")
    else:
        m=verify_hosting(a.date);reserve_test(query,run_id,m)
        # Report counts; never mutate production tables.
        print("PHASE9_PRODUCTION_COUNTS "+canonical({t:query("SELECT COUNT(*) AS n FROM "+t)[0]["n"] for t in ("posts","reservations","used_ayahs","used_hadiths")}))
if __name__=="__main__":
    try:main()
    except SmokeError as e:sys.exit("BLOCKED: "+str(e))
    except Exception:sys.exit("BLOCKED: unexpected Phase 9 error; no raw responses or credentials logged")
