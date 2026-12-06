"""Verify candidate source pairs against pinned publisher exports and register aliases.
No AI calls, post writes, reservations, source text output or independent reviewer claims.
"""
import json,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from phase14_generation import settings,metadata,quran,hadith,canonical,sha,SmokeError
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
SOURCE="hadeethenc-urdu-v1.36.0"
def eligible_topics(query,seeds):
    """Select only unused source pairs with an exact verified alias."""
    rows=query("SELECT source_record_id,canonical_id,status FROM hadith_alias_registry WHERE source_id=?",[SOURCE])
    aliases={r["source_record_id"]:r for r in rows}
    used_ayah={r["ayah_id"] for r in query("SELECT ayah_id FROM used_ayahs")}
    used_hadith=query("SELECT canonical_id,source_record_id FROM used_hadiths")
    used_ids={r["source_record_id"] for r in used_hadith}
    used_canonical={r["canonical_id"] for r in used_hadith}
    return {topic for topic,s in seeds.items() if s["ayah_id"] not in used_ayah and s["hadith_provider_id"] not in used_ids and s["canonical_id"] not in used_canonical and aliases.get(s["hadith_provider_id"])=={"source_record_id":s["hadith_provider_id"],"canonical_id":s["canonical_id"],"status":"VERIFIED"}}
def verify(topic,s):
    a,hid=s["ayah_id"],s["hadith_provider_id"]
    q=quran(*map(int,a.split(":")));h=hadith(hid)
    m=metadata(q,h,a,hid,s)
    evidence={"topic_id":topic,"metadata":m,"evidence_links":s["evidence_links"],"scope":"PINNED_SOURCE_AND_COLLECTION_METADATA_ONLY"}
    return topic,s,sha(canonical(evidence).encode())
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    seeds=settings()["candidate_seeds"]
    existing={r["source_record_id"]:r for r in query("SELECT source_record_id,canonical_id,status FROM hadith_alias_registry WHERE source_id=?",[SOURCE])}
    pending=[(t,s) for t,s in seeds.items() if s["hadith_provider_id"] not in existing]
    def checked(item):
        try:return verify(*item)
        except Exception as e:
            print("SOURCE_LIBRARY HOLD "+item[0]+" "+type(e).__name__,flush=True)
            return None
    passed=0
    with ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(checked,pending):
            if result is None:continue
            t,s,evidence=result
            query("INSERT INTO hadith_alias_registry(source_id,source_record_id,canonical_id,collection_reference,evidence_id,reviewed_at,status) VALUES(?,?,?,?,?,strftime('%Y-%m-%dT%H:%M:%fZ','now'),'VERIFIED') ON CONFLICT(source_id,source_record_id) DO NOTHING",[SOURCE,s["hadith_provider_id"],s["canonical_id"],s["collection_reference"],"SOURCE-EXPORT-"+evidence])
            row=query("SELECT canonical_id,status,evidence_id FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[SOURCE,s["hadith_provider_id"]])
            if row!=[{"canonical_id":s["canonical_id"],"status":"VERIFIED","evidence_id":"SOURCE-EXPORT-"+evidence}]:raise SmokeError("ALIAS_READBACK")
            passed+=1
            print("SOURCE_LIBRARY PASS "+t,flush=True)
    from phase27_approved import available_pairs
    eligible=available_pairs(query,seeds)
    print("SOURCE_LIBRARY SUMMARY total="+str(len(seeds))+" new_verified="+str(passed)+" available="+str(len(eligible)),flush=True)
    if len(eligible)<1 or passed!=len(pending):raise SmokeError("SOURCE_LIBRARY_INCOMPLETE")
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("SOURCE_LIBRARY HOLD "+type(e).__name__)
