"""Pin exact source versions and hashes; never infer collection numbers."""
import re
from phase14_generation import metadata,quran,hadith,SmokeError
IDS=("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0")
def rights_ok(query):
    rows=query("SELECT source_id,rights_status,social_media_allowed,roman_script_allowed,commercial_allowed FROM source_registry WHERE source_id IN (?,?,?)",list(IDS))
    return len(rows)==3 and {r["source_id"] for r in rows}==set(IDS) and all(r["rights_status"]=="APPROVED" and r["social_media_allowed"]==1 and r["roman_script_allowed"]==0 and r["commercial_allowed"]==0 for r in rows)
def verify(candidate,query,qfetch=quran,hfetch=hadith):
    if not rights_ok(query):raise SmokeError("RIGHTS_HOLD")
    a,hid=candidate["ayah_id"],candidate["hadith_provider_id"]
    q=qfetch(*map(int,a.split(":")));h=hfetch(hid)
    m=metadata(q,h,a,hid)
    # Accept only an explicitly adjacent collection and number. Ambiguity is HOLD.
    combined=h["reference"]+" "+h["attribution"]
    matches=set()
    for name,arabic in (("bukhari","البخاري"),("muslim","مسلم")):
        for n in re.findall(arabic+r"\s*[:،]?\s*\(?\s*([1-9][0-9]{0,5})\s*\)?(?!\d)",combined):
            matches.add(name+":"+n)
    return {"source_metadata":m,"canonical_id":next(iter(matches)) if len(matches)==1 else None,"canonical_evidence_status":"EXPLICIT_SINGLE_REFERENCE" if len(matches)==1 else "HOLD_AMBIGUOUS_REFERENCE","rights_scope":"VERBATIM_NONCOMMERCIAL"}
