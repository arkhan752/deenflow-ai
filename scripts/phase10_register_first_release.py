"""Register conditional first-release source scope and verified alias.
Owner attestation is recorded as such. Not a provider-specific letter.
No publication, reservation, full-source AI call or false editorial verdict.
"""
import datetime as dt,json,sys
from phase9_daily import ROOT,canonical,sha,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from phase10_prepare_release import require
from verbatim_source import quran,hadith
import content_engine as ce
STAGE="dea736271492263dde4c46b707ddd5e07742105cee29187b11696affd8efe89e"
IDS=("quranenc-urdu-junagarhi-1.1.3-first-release","hadeethenc-urdu-v1.36.0-first-release")
CANONICAL="muslim:2999"
def insert_exact(query,table,key,row):
    cols=list(row);where=" AND ".join(k+"=?" for k in key);params=[row[k] for k in key]
    old=query("SELECT "+",".join(cols)+" FROM "+table+" WHERE "+where,params)
    require(not old or old==[row],"REGISTRY_CONFLICT")
    query("INSERT INTO "+table+"("+",".join(cols)+") VALUES("+",".join("?" for _ in cols)+") ON CONFLICT("+",".join(key)+") DO NOTHING",list(row.values()))
    require(query("SELECT "+",".join(cols)+" FROM "+table+" WHERE "+where,params)==[row],"REGISTRY_READBACK")
def register(query,q,h,approval):
    rows=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_STAGE'",["FIRST-RELEASE-STAGED-"+STAGE])
    require(len(rows)==1 and rows[0]["outcome"]=="STAGED_PRIVATE" and sha(rows[0]["detail"].encode())==STAGE,"STAGE_NOT_FOUND")
    manifest=json.loads(rows[0]["detail"])
    require(manifest["approval_sha256"]==ce.digest(approval) and approval["source_reuse_compliance"]=="VERIFIED_AS_ATTESTED_BY_OWNER" and approval["independent_qualified_review"]=="COMPLETED_AS_ATTESTED_BY_OWNER","ATTESTATION_MISMATCH")
    require(q["id"]=="2:153" and h["id"]=="3298" and h["grade"]=="صحيح" and any("2999" in h[k] for k in ("reference","attribution")),"SOURCE_IDENTITY")
    expected={"quran_arabic":q["arabic_sha256"],"quran_urdu":q["urdu_sha256"],"quran_notice":sha(q["source_notice"].encode()),"hadith_urdu":h["urdu_sha256"],"hadith_notice":sha(h["source_notice"].encode())}
    require(manifest["source_hashes"]==expected,"CURRENT_SOURCE_CHANGED")
    require(q["version"]=="1.1.3" and h["version"]=="v1.36.0","SOURCE_VERSION")
    evidence="FIRST-RELEASE-STAGED-"+STAGE
    when="2026-12-04T00:00:00Z" # date precision only; owner attestation calendar date
    common={"license_name":"Conditional unmodified republication; first release only; owner terms attestation; no ads or monetization","rights_status":"APPROVED","roman_script_allowed":0,"social_media_allowed":1,"commercial_allowed":0,"evidence_id":evidence,"reviewed_at":when}
    source_rows=[
        dict(source_id=IDS[0],provider="QuranEnc",edition="Urdu Junagarhi 1.1.3; exact first release only",translator="Muhammad Ibrahim Junagarhi",publisher="QuranEnc.com; supervised by Rowwad Translation Center",source_url=q["source_url"],terms_url="https://quranenc.com/en/home/about/conditions",source_version=q["version"],payload_sha256=q["export_sha256"],**common),
        dict(source_id=IDS[1],provider="HadeethEnc",edition="Original Urdu v1.36.0; exact first release only",translator=None,publisher="HadeethEnc.com",source_url=h["source_url"],terms_url="https://hadeethenc.com/en",source_version=h["version"],payload_sha256=h["export_sha256"],**common)]
    # Distinct IDs avoid changing general-purpose PENDING registry records.
    # Only a future scoped candidate whose stage hash matches may use them.
    for row in source_rows:insert_exact(query,"source_registry",["source_id"],row)
    # Official provider record and public collection match were reviewed.
    # Canonical ID follows collection:number, not provider-specific ID.
    alias={"source_id":IDS[1],"source_record_id":"3298","canonical_id":CANONICAL,"collection_reference":"Sahih Muslim 2999","evidence_id":evidence,"reviewed_at":when,"status":"VERIFIED"}
    conflicts=query("SELECT canonical_id FROM hadith_alias_registry WHERE source_record_id=? AND status='VERIFIED'",["3298"])
    require(all(x["canonical_id"]==CANONICAL for x in conflicts),"ALIAS_CONFLICT")
    insert_exact(query,"hadith_alias_registry",["source_id","source_record_id"],alias)
    # Store attestation/evidence, not a fabricated authenticated scholar identity.
    audit={"scope":"EXACT_FIRST_RELEASE_ONLY","stage_sha256":STAGE,"source_ids":list(IDS),"canonical_hadith_id":CANONICAL,"source_terms_basis":"PUBLISHED_CONDITIONAL_TERMS_AND_OWNER_ATTESTATION","religious_review":"OWNER_ATTESTED","provider_reply_received":False,"production_ready":False}
    encoded=canonical(audit);key="FIRST-RELEASE-REGISTRY-"+STAGE
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'FIRST_RELEASE_REGISTRY','SCOPED_REGISTERED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_REGISTRY')",[key,encoded,key])
    require(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_REGISTRY'",[key])==[{"outcome":"SCOPED_REGISTERED","detail":encoded}],"REGISTRY_AUDIT")
    return audit
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token);query=lambda sql,params=None:remote(db,token,sql,params)
    approval=json.loads((ROOT/"config/first_release_owner_review.json").read_text())
    print("FIRST_RELEASE_SCOPED_REGISTRY_PASS "+canonical(register(query,quran(2,153),hadith("3298"),approval)))
if __name__=="__main__":
    try:main()
    except SmokeError as e:sys.exit("FIRST_RELEASE_REGISTRY_HOLD "+(str(e) if str(e).isupper() and len(str(e))<64 else "SANITIZED"))
    except Exception:sys.exit("FIRST_RELEASE_REGISTRY_HOLD SANITIZED")
