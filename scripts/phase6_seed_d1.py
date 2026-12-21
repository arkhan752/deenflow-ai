"""Apply Phase 6 additive D1 schema and original topic library. No AI or posts."""
import json
import re
import sqlite3
import time
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
sys.path.insert(0,str(ROOT/"topics"))
from phase3_cloudflare import api,secret,verify_schema,SmokeError
from topic_engine import load_library

SQL_OBJECTS="SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT GLOB 'sqlite_*' AND name NOT GLOB '_cf_*'"
def objects(rows):
    return {(r["type"],r["name"]):" ".join(r["sql"].split()) for r in rows}
def statements(path):
    pending=""
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.lstrip().startswith("--"):continue
        pending+=line
        if sqlite3.complete_statement(pending):
            yield pending
            pending=""
    if pending.strip():raise SmokeError("Incomplete migration statement")
def expected_objects(include_editorial=False,include_daily=False):
    with sqlite3.connect(":memory:") as db:
        db.executescript((ROOT/"db/migrations/0001_initial.sql").read_text())
        db.executescript((ROOT/"db/migrations/0002_topic_intelligence.sql").read_text())
        if include_editorial or include_daily:
            db.executescript((ROOT/"db/migrations/0003_editorial.sql").read_text())
        if include_daily:
            db.executescript((ROOT/"db/migrations/0004_daily_automation.sql").read_text())
        db.row_factory=sqlite3.Row
        return objects(db.execute(SQL_OBJECTS).fetchall())
def read_with_retry(path,token,method="GET",body=None):
    for attempt in range(3):
        try:
            return api(path,token,method,body)
        except SmokeError as error:
            transient=str(error).startswith(("Network or JSON response failure", "Cloudflare HTTP 408;",
                "Cloudflare HTTP 500;", "Cloudflare HTTP 502;", "Cloudflare HTTP 503;", "Cloudflare HTTP 504;"))
            if not transient or attempt==2:
                raise
            time.sleep(2**attempt)

def remote(db_id,token,sql,params=None):
    body={"sql":sql}
    if params is not None:body["params"]=params
    # D1 transports even SELECT via POST. Retry only single read statements.
    read_only=re.match(r"^\s*SELECT\b",sql,re.I) and ";" not in sql.rstrip().removesuffix(";")
    call=read_with_retry if read_only else api
    result=call("/d1/database/"+db_id+"/query",token,"POST",body)
    if not isinstance(result,list) or len(result)!=1 or result[0].get("success") is not True:
        raise SmokeError("D1 operation not confirmed")
    return result[0].get("results",[])
def find_db(token):
    rows=read_with_retry("/d1/database?name=deenflow-db&per_page=100",token)
    found=[r for r in rows if r.get("name")=="deenflow-db"]
    if len(found)!=1:raise SmokeError("Exactly one existing deenflow-db required; no database creation")
    db_id=found[0].get("uuid","")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",db_id):raise SmokeError("Invalid D1 UUID")
    return db_id
def seed_batches(rows,query):
    # Existing same-ID rows must match exactly. Never overwrite or re-enable topics.
    existing={r["topic_id"]:r for r in query("SELECT topic_id,title,category FROM topics")}
    concepts={r["topic_id"]:r for r in query("SELECT topic_id,concept_id,research_objective FROM topic_concepts")}
    for row in rows:
        key=row["topic_id"]
        for table,fields in ((existing,("title","category")),(concepts,("concept_id","research_objective"))):
            if key in table and any(table[key][f]!=row[f] for f in fields):
                raise SmokeError("Topic library conflicts with existing data; no overwrite")
    for i in range(0,len(rows),20):
        part=rows[i:i+20]
        values=",".join(["(?,?,?)"]*len(part))
        query("INSERT INTO topics(topic_id,title,category) VALUES "+values+" ON CONFLICT(topic_id) DO NOTHING",
              [r[k] for r in part for k in ("topic_id","title","category")])
        query("INSERT INTO topic_concepts(topic_id,concept_id,research_objective) VALUES "+values+" ON CONFLICT(topic_id) DO NOTHING",
              [r[k] for r in part for k in ("topic_id","concept_id","research_objective")])
    result={r["topic_id"]:r for r in query("SELECT t.topic_id,t.title,t.category,c.concept_id,c.research_objective FROM topics t JOIN topic_concepts c ON c.topic_id=t.topic_id")}
    if any(result.get(r["topic_id"])!=r for r in rows):raise SmokeError("Seed readback mismatch")
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN")
    db_id=find_db(token)
    verify_schema(db_id,token)
    query=lambda sql,params=None:remote(db_id,token,sql,params)
    current=objects(query(SQL_OBJECTS));expected=expected_objects();full=expected_objects(True);daily=expected_objects(True,True)
    if any(k not in daily or v!=daily[k] for k,v in current.items()):
        raise SmokeError("Existing D1 schema contains unexpected definitions; review manually")
    # Initial migration safe only if no active history; already-applied schema may
    # be verified later without modifying historical posts.
    if ("trigger","phase6_reservation_gate") not in current:
        state=query("SELECT COUNT(*) AS n FROM posts WHERE state IN ('PUBLISHED','PUBLISHING','PUBLISH_UNCERTAIN') OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=posts.post_id)")
        if state!=[{"n":0}]:raise SmokeError("Active post history requires reviewed migration plan")
    for sql in statements(ROOT/"db/migrations/0002_topic_intelligence.sql"):
        query(sql)
    if objects(query(SQL_OBJECTS)) not in (expected,full,daily):raise SmokeError("Remote Phase 6 schema readback mismatch")
    print("Phase 6 additive D1 schema PASS: tables, indexes and triggers verified")
    seed_batches(load_library(),query)
    print("Phase 6 topic seed PASS: all 50 original topic rows and concept mappings read back; no religious text or posts")
if __name__=="__main__":
    try:main()
    except SmokeError as exc:
        print("BLOCKED: "+str(exc),file=sys.stderr);sys.exit(1)
    except Exception:
        print("BLOCKED: Phase 6 migration incomplete; inspect sanitized logs and existing schema; no reset",file=sys.stderr);sys.exit(1)
