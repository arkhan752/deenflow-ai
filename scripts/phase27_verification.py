"""Pin exact source versions and hashes; never infer collection numbers."""
import re,unicodedata
from phase14_generation import metadata,quran,hadith,SmokeError
IDS=("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0")
def rights_ok(query):
    rows=query("SELECT source_id,rights_status,social_media_allowed,roman_script_allowed,commercial_allowed FROM source_registry WHERE source_id IN (?,?,?)",list(IDS))
    return len(rows)==3 and {r["source_id"] for r in rows}==set(IDS) and all(r["rights_status"]=="APPROVED" and r["social_media_allowed"]==1 and r["roman_script_allowed"]==0 and r["commercial_allowed"]==0 for r in rows)
def canonical_candidates(attribution):
    # Only source attribution, never bibliography, page numbers or arbitrary digits.
    text="".join(c for c in unicodedata.normalize("NFKC",attribution) if unicodedata.category(c)!="Mn")
    text=text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹","01234567890123456789"))
    found=set()
    for name,arabic in (("bukhari","البخاري"),("muslim","مسلم")):
        pattern=r"(?<!\w)(?:و)?"+arabic+r"\s*(?:رقم(?:\s+الحديث)?\s*[:：]?\s*|[:：]\s*|\(\s*)([1-9][0-9]{0,5})(?![\d/])"
        for n in re.findall(pattern,text):found.add(name+":"+n)
        for n in re.findall(r"(?<!\w)(?:و)?"+arabic+r"\s+([1-9][0-9]{0,5})(?![\d/])",text):found.add(name+":"+n)
    return found
def verify(candidate,query,qfetch=quran,hfetch=hadith):
    if not rights_ok(query):raise SmokeError("RIGHTS_HOLD")
    a,hid=candidate["ayah_id"],candidate["hadith_provider_id"]
    q=qfetch(*map(int,a.split(":")));h=hfetch(hid)
    m=metadata(q,h,a,hid)
    matches=canonical_candidates(h["attribution"])
    status="EXPLICIT_SINGLE_REFERENCE" if len(matches)==1 else "HOLD_MISSING_REFERENCE" if not matches else "HOLD_AMBIGUOUS_REFERENCE"
    from phase9_daily import sha
    return {"source_metadata":m,"canonical_id":next(iter(matches)) if len(matches)==1 else None,"canonical_evidence_status":status,"attribution_sha256":sha(h["attribution"].encode()),"rights_scope":"VERBATIM_NONCOMMERCIAL"}
