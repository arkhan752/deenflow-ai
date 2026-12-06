"""Dynamic append-only D1 candidate queue, using existing audited schema."""
import json
from phase9_daily import canonical,sha,SmokeError
STAGE="PHASE27_SOURCE_CANDIDATE"
def key(c):return "SOURCE27-"+sha(canonical([c["topic_id"],c["ayah_id"],c["hadith_provider_id"]]).encode())[:32]
def queue(query):
    rows=query("SELECT run_id,outcome,detail FROM execution_logs WHERE stage=? ORDER BY log_id LIMIT 1000",[STAGE])
    if len(rows)>=1000:raise SmokeError("QUEUE_LIMIT")
    return [dict(run_id=r["run_id"],outcome=r["outcome"],detail=json.loads(r["detail"])) for r in rows]
def put(query,c,evidence,status):
    if status not in ("HOLD_TOPIC_MISMATCH","HOLD_CANONICAL_REFERENCE","HOLD_QUALIFIED_RELIGIOUS_REVIEW","HOLD_SOURCE_VERIFICATION"):raise SmokeError("INVALID_CANDIDATE_STATUS")
    record={"candidate":c,"evidence":evidence,"publishable":False,"independent_review":False}
    digest=key(c);detail=canonical(record)
    inserted=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE stage=? AND (run_id=? OR json_extract(detail,'$.candidate.hadith_provider_id')=? OR json_extract(detail,'$.candidate.ayah_id')=?)) AND NOT EXISTS(SELECT 1 FROM used_ayahs WHERE ayah_id=?) AND NOT EXISTS(SELECT 1 FROM used_hadiths WHERE source_record_id=? OR canonical_id=?) RETURNING run_id",[digest,STAGE,status,detail,STAGE,digest,c["hadith_provider_id"],c["ayah_id"],c["ayah_id"],c["hadith_provider_id"],evidence.get("canonical_id")])
    if not inserted:return False
    if query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[digest,STAGE])!=[{"outcome":status,"detail":detail}]:raise SmokeError("CANDIDATE_READBACK")
    return True
