"""Seed reviewed source metadata and run a nonpublishing live D1 topic planning check."""
import datetime as dt
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
sys.path.insert(0,str(ROOT/"topics"))
from phase6_seed_d1 import find_db,remote,objects,expected_objects
from phase3_cloudflare import secret,SmokeError
from topic_engine import select_daily,load_library,digest
FIELDS=("source_id","provider","edition","translator","publisher","source_url","terms_url","license_name","source_version","payload_sha256","rights_status","roman_script_allowed","social_media_allowed","commercial_allowed","evidence_id","reviewed_at")
def seed_registry(query):
    cfg=json.loads((ROOT/"config/source_registry_seed.json").read_text())
    rows=cfg["rows"]
    if len(rows)!=3 or any(set(r)!=set(FIELDS) for r in rows):raise SmokeError("Invalid registry seed shape")
    for r in rows:
        if r["provider"]!="Tanzil" and (r["rights_status"]!="PENDING" or any(r[k]!=0 for k in ("roman_script_allowed","social_media_allowed","commercial_allowed"))):raise SmokeError("Unapproved translation rights requested")
        if r["provider"]=="Tanzil" and (r["roman_script_allowed"]!=0 or r["commercial_allowed"]!=0 or r["rights_status"]!="APPROVED"):raise SmokeError("Tanzil scope mismatch")
        old=query("SELECT "+",".join(FIELDS)+" FROM source_registry WHERE source_id=?",[r["source_id"]])
        if old and old!=[r]:raise SmokeError("Existing source metadata differs; no overwrite")
        query("INSERT INTO source_registry("+",".join(FIELDS)+") VALUES("+",".join(["?"]*len(FIELDS))+") ON CONFLICT(source_id) DO NOTHING",[r[f] for f in FIELDS])
        if query("SELECT "+",".join(FIELDS)+" FROM source_registry WHERE source_id=?",[r["source_id"]])!=[r]:raise SmokeError("Source metadata readback failed")
    print("Source registry seed PASS: Tanzil verbatim-only, QuranEnc and HadeethEnc pending; three metadata records verified")
def history(query):
    condition="(p.state IN ('PUBLISHED','PUBLISHING','PUBLISH_UNCERTAIN') OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=p.post_id))"
    count=query("SELECT COUNT(*) AS n FROM posts p WHERE "+condition)[0]["n"]
    if type(count) is not int or not 0<=count<=10000:raise SmokeError("History beyond bounded smoke check")
    result=[];after=""
    while len(result)<count:
        rows=query("SELECT p.post_id,p.topic_id,t.category,m.concept_id,p.publish_date,CASE WHEN p.state IN ('PUBLISHED','PUBLISHING','PUBLISH_UNCERTAIN') THEN p.state ELSE 'RESERVED' END AS state FROM posts p JOIN topics t ON t.topic_id=p.topic_id LEFT JOIN post_topic_metadata m ON m.post_id=p.post_id WHERE "+condition+" AND p.post_id>? ORDER BY p.post_id LIMIT 200",[after])
        if not rows:raise SmokeError("Incomplete history pagination")
        result.extend(rows);after=rows[-1]["post_id"]
    if len(result)!=count or query("SELECT COUNT(*) AS n FROM posts p WHERE "+condition)!=[{"n":count}]:raise SmokeError("History changed during smoke check")
    return result
def planning_smoke(query):
    library=load_library()
    actual=query("SELECT t.topic_id,t.title,t.category,t.enabled,c.concept_id,c.research_objective FROM topics t JOIN topic_concepts c ON c.topic_id=t.topic_id ORDER BY t.topic_id")
    expected={r["topic_id"]:r for r in library}
    if len(actual)!=len(expected):raise SmokeError("Topic library count mismatch")
    for row in actual:
        enabled=row.pop("enabled")
        if row!=expected.get(row["topic_id"]) or enabled not in (0,1):raise SmokeError("Topic library metadata mismatch")
        row["enabled"]=bool(enabled)
    # Audit-only planning, not a reservation or content selection authorization.
    records=history(query)
    target=(dt.datetime.now(ZoneInfo("Asia/Kolkata")).date()+dt.timedelta(days=1)).isoformat()
    seed="phase6-live-dry-run-"+target
    selection=select_daily(target,actual,records,seed,history_complete=True)
    if selection.get("status")!="SELECTED" or selection.get("publishable") is not False:raise SmokeError("Dry-run selection did not produce an eligible topic")
    topic=selection["selected_topic"]["topic_id"]
    run_id="DRYRUN-"+digest([target,seed,selection["history_digest"]])[:24]
    vals=[run_id,target,seed,json.dumps(selection["candidate_pool"],sort_keys=True),json.dumps(selection["rejection_reasons"],sort_keys=True),topic,"SELECTED"]
    cols="run_id,target_date,random_seed,candidate_pool_json,rejection_reasons_json,selected_topic_id,status"
    query("INSERT INTO topic_selection_runs("+cols+") VALUES(?,?,?,?,?,?,?) ON CONFLICT(run_id) DO NOTHING",vals)
    if query("SELECT "+cols+" FROM topic_selection_runs WHERE run_id=?",[run_id])!=[dict(zip(cols.split(","),vals))]:raise SmokeError("Dry-run audit readback mismatch")
    print("Live D1 planning PASS: verified topic library, history count "+str(len(records))+", eligible candidate count "+str(len(selection["candidate_pool"]))+", audit row read back; no post or reservation created")
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db_id=find_db(token)
    query=lambda sql,params=None:remote(db_id,token,sql,params)
    from phase6_seed_d1 import SQL_OBJECTS
    if objects(query(SQL_OBJECTS)) not in (expected_objects(),expected_objects(True),expected_objects(True,True)):raise SmokeError("Unexpected database schema")
    seed_registry(query)
    planning_smoke(query)
if __name__=="__main__":
    try:main()
    except SmokeError as e:
        print("BLOCKED: "+str(e),file=sys.stderr);sys.exit(1)
    except Exception:
        print("BLOCKED: metadata or planning check incomplete; no raw response logged",file=sys.stderr);sys.exit(1)
