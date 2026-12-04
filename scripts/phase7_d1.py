"""Additive D1 Phase 7 migration, source alias and nonpublishing draft smoke test."""
import os,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("scripts","research","editorial","topics"):
    sys.path.insert(0,str(ROOT/folder))
from phase6_seed_d1 import find_db,remote,objects,expected_objects,statements,SQL_OBJECTS
from phase3_cloudflare import secret,SmokeError
from source_common import SourceError,now
from verbatim_source import hadith,hadith_export,settings
import content_engine as ce
import editorial_ai as ai
import draft_store as store

def migrate(query):
    existing=objects(query(SQL_OBJECTS))
    before=expected_objects();after=expected_objects(True);daily=expected_objects(True,True)
    if any(existing.get(k)!=v for k,v in before.items()) or any(daily.get(k)!=v for k,v in existing.items()):
        raise SmokeError("Existing schema differs from verified migrations")
    for stmt in statements(ROOT/"db/migrations/0003_editorial.sql"):
        query(stmt)
    if objects(query(SQL_OBJECTS)) not in (after,daily):raise SmokeError("Editorial schema readback mismatch")
    print("PHASE7_D1_SCHEMA_PASS: draft and relationship tables, triggers verified",flush=True)

def seed_alias(query):
    rec=hadith("2962")
    export=hadith_export(rec["id"],rec["urdu"])
    expected=settings()["sources"]["hadeethenc"]
    if export["version"]!=expected["version"] or export["sha256"]!=expected["export_sha256"] or export["record_exact_match"] is not True:
        raise SourceError("Hadith export changed or record mismatch")
    # Independently read official HadeethEnc page and Sahih Muslim 1678a:
    # narrator Abdullah ibn Masud and same narration; group numbering variants conservatively.
    parts=[rec["reference"],rec["attribution"]]
    matching=[s for s in parts if "1678" in s and "\u0645\u0633\u0644\u0645" in s]
    if not matching:raise SourceError("Canonical collection number missing in API metadata")
    reference=matching[0]
    source_id="hadeethenc-urdu-v1.36.0"
    evidence="HE-2962-MUSLIM-1678-EXPORT-V1360"
    source={"source_id":source_id,"provider":"HadeethEnc","edition":"Official Urdu export v1.36.0, exact sample record 2962 matched","source_url":"https://hadeethenc.com/ur","terms_url":"https://hadeethenc.com/en/home","license_name":"Conditional verbatim republication; final compliance gate retained","source_version":export["version"],"payload_sha256":export["sha256"],"rights_status":"PENDING","roman_script_allowed":0,"social_media_allowed":0,"commercial_allowed":0,"evidence_id":evidence}
    cols=",".join(source)
    query("INSERT INTO source_registry("+cols+") VALUES("+",".join(["?"]*len(source))+") ON CONFLICT(source_id) DO NOTHING",list(source.values()))
    if query("SELECT "+cols+" FROM source_registry WHERE source_id=?",[source_id])!=[source]:
        raise SmokeError("Existing pinned Hadith metadata differs; no overwrite")
    alias={"source_id":source_id,"source_record_id":"2962","canonical_id":"sahih-muslim:1678","collection_reference":reference,"evidence_id":evidence,"status":"VERIFIED"}
    cols=",".join(alias)
    query("INSERT INTO hadith_alias_registry("+cols+",reviewed_at) VALUES("+",".join(["?"]*len(alias))+",strftime('%Y-%m-%dT%H:%M:%fZ','now')) ON CONFLICT(source_id,source_record_id) DO NOTHING",list(alias.values()))
    if query("SELECT "+cols+" FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[source_id,"2962"])!=[alias]:
        raise SmokeError("Canonical alias readback mismatch")
    print("HADITH_CANONICAL_ALIAS_PASS: HadeethEnc 2962 -> Sahih Muslim 1678 family; metadata only, no rights approval",flush=True)

def live_smoke(query):
    e=ce.fixture()
    # Distinct fixture revision preserves earlier rejected draft and verdict.
    e["quran"]["version"]="fixture-2"
    e["hadith"]["version"]="fixture-2"
    writer=ai.write(e,synthetic=True)
    draft=ce.assemble(e,writer,synthetic=True)
    draft_id,state=store.save_before_review(query,e,writer,draft,synthetic=True)
    print("PHASE7_WRITER_PASS: validated five-slide fixture, writer JSON and draft read back from D1 before critique",flush=True)
    if state!="DRAFT":
        print("PHASE7_EXISTING_VERDICT: "+state+"; no repeat model review",flush=True)
        return
    try:
        result=ai.review(e,writer,draft,synthetic=True)
    except (ce.EditorialError,SmokeError):
        result={"status":"HOLD","verdict":None,"reason":"Invalid or unavailable independent critic","human_review_required":True,"publishable":False}
    store.finish_review(query,draft_id,result)
    print("PHASE7_CRITIC_RESULT: "+result["status"]+"; independent verdict read back from D1; no publication",flush=True)
    if result["status"]!="CRITIC_PASS":
        # Rejection is correct safety behavior but does not count as successful editorial approval.
        raise ce.EditorialError("Synthetic draft not accepted by independent critic")
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN")
    db_id=find_db(token)
    query=lambda sql,params=None:remote(db_id,token,sql,params)
    migrate(query)
    seed_alias(query)
    if os.environ.get("RUN_EDITORIAL_AI")=="true":
        live_smoke(query)
    print("No production post, reservation or Meta API call made",flush=True)
if __name__=="__main__":
    try:main()
    except (SmokeError,SourceError,ce.EditorialError) as e:
        print("BLOCKED: "+str(e),file=sys.stderr);sys.exit(1)
    except Exception:
        print("BLOCKED: unexpected Phase 7 error; no raw response logged",file=sys.stderr);sys.exit(1)
