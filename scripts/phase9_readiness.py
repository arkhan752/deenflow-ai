"""Read-only audit of the actual prerequisite state. No approvals or production writes."""
import json,sys
from pathlib import Path
from phase9_daily import ROOT,config,canonical,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
def audit(query):
    def read(p):return json.loads((ROOT/p).read_text())
    ec=read("config/editorial_config.json");tc=read("config/topic_engine_config.json");vc=read("config/visual_config.json");ac=config()
    counts={
      "approved_relationships":query("SELECT COUNT(*) AS n FROM editorial_relationships WHERE status='APPROVED'")[0]["n"],
      "real_critic_pass":query("SELECT COUNT(*) AS n FROM editorial_drafts WHERE kind='VERIFIED_SOURCE' AND state='CRITIC_PASS'")[0]["n"],
      "approved_social_sources":query("SELECT COUNT(*) AS n FROM source_registry WHERE rights_status='APPROVED' AND social_media_allowed=1")[0]["n"],
      "verified_hadith_aliases":query("SELECT COUNT(*) AS n FROM hadith_alias_registry WHERE status='VERIFIED'")[0]["n"],
      **{t:query("SELECT COUNT(*) AS n FROM "+t)[0]["n"] for t in ("posts","reservations","used_ayahs","used_hadiths")}
    }
    flags={"real_source_ai_enabled":ec["real_source_ai_enabled"],"full_post_semantic_calibrated":tc["similarity"]["calibrated"],"real_source_rendering":vc["allow_real_source_rendering"],"automatic_ai":ac["automatic_ai_enabled"],"production_reservation":ac["production_reservation_enabled"],"production_publishing":ac["production_publishing_enabled"]}
    return {"counts":counts,"flags":flags,"status":"HOLD","reason":"No automatic approval from technical counts; trusted gate receipts and production integration required"}
if __name__=="__main__":
    try:
        token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
        print("PHASE9_READINESS_AUDIT "+canonical(audit(lambda sql,params=None:remote(db,token,sql,params))))
    except Exception:sys.exit("BLOCKED: readiness audit unavailable; no approvals inferred")
