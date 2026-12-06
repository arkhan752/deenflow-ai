"""Explicit reviewed-pair intake. No reviewer reports are fabricated or auto-created.
Run only with a genuinely supplied qualified-review JSON file. No public source prose.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research"):sys.path.insert(0,str(ROOT/f))
from phase27_approved import STAGE,SOURCE,need,digest,verified_candidate,make_seed
from phase27_verification import verify
from phase9_daily import canonical
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
def admit(query,review,verify_fn=verify):
    key=review["candidate_run_id"];c,ev=verified_candidate(query,key)
    seed=make_seed(c,ev,review,key)
    need(verify_fn(c,query)==ev.get("source_evidence",ev),"FRESH_SOURCE_EVIDENCE_CHANGED")
    need(not query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[seed["ayah_id"]]) and not query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=? OR source_record_id=?",[seed["canonical_id"],seed["hadith_provider_id"]]),"REFERENCE_USED")
    need(not query("SELECT run_id FROM execution_logs WHERE run_id=? AND stage=? AND outcome='REVOKED'",[key,STAGE]),"REVIEW_REVOKED")
    evidence_id="PHASE27-"+digest(seed)
    query("INSERT INTO hadith_alias_registry(source_id,source_record_id,canonical_id,collection_reference,evidence_id,reviewed_at,status) SELECT ?,?,?,?,?,?,'VERIFIED' WHERE NOT EXISTS(SELECT 1 FROM hadith_alias_registry WHERE canonical_id=?) ON CONFLICT(source_id,source_record_id) DO NOTHING",[SOURCE,seed["hadith_provider_id"],seed["canonical_id"],seed["collection_reference"],evidence_id,review["reviewed_at"],seed["canonical_id"]])
    expected={"canonical_id":seed["canonical_id"],"collection_reference":seed["collection_reference"],"status":"VERIFIED","evidence_id":evidence_id}
    need(query("SELECT canonical_id,collection_reference,status,evidence_id FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[SOURCE,seed["hadith_provider_id"]])==[expected],"ALIAS_CONFLICT")
    detail=canonical({"review":review,"seed_sha256":digest(seed),"reviewer_identity_independently_verified":False})
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'APPROVED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,detail,key,STAGE])
    need(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE])==[{"outcome":"APPROVED","detail":detail}],"APPROVAL_READBACK")
    return seed
def main():
    if len(sys.argv)!=2:raise SystemExit("Supply private qualified-review JSON file")
    path=Path(sys.argv[1]);need(path.is_file() and 0<path.stat().st_size<=8192,"REVIEW_FILE")
    review=json.loads(path.read_text())
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    admit(lambda sql,params=None:remote(db,token,sql,params),review)
    print("PHASE27 REVIEWED_PAIR_ADMITTED")
if __name__=="__main__":main()
