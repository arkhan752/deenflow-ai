"""HadeethEnc dual-language research and strict authenticity gate."""
from source_common import SourceError,RightsBlocked,config,read_json,required_text,positive_id,rights_gate,now

BASE="https://hadeethenc.com/api/v1"
def languages():
    data,_=read_json(BASE+"/languages")
    if not isinstance(data,list):
        raise SourceError("Unexpected HadeethEnc language catalog")
    codes={required_text(item,"code") for item in data}
    if not {"ar","ur"}<=codes:
        raise SourceError("Required HadeethEnc languages unavailable")
    return codes
def fetch_pair(hadith_id):
    hid=positive_id(hadith_id)
    ar,arhash=read_json(BASE+"/hadeeths/one/?language=ar&id="+hid)
    ur,urhash=read_json(BASE+"/hadeeths/one/?language=ur&id="+hid)
    return validate_pair(hid,ar,ur,arhash,urhash)
def validate_pair(hid,ar,ur,arhash,urhash):
    if not isinstance(ar,dict) or not isinstance(ur,dict) or positive_id(ar.get("id"))!=hid or positive_id(ur.get("id"))!=hid:
        raise SourceError("HadeethEnc Arabic/Urdu ID mismatch")
    return {"id":hid,"arabic":required_text(ar,"hadeeth"),"urdu":required_text(ur,"hadeeth"),
            "grade":required_text(ar,"grade"),"urdu_grade":ur.get("grade"),"reference":required_text(ar,"reference"),
            "attribution":required_text(ar,"attribution"),"source_url":"https://hadeethenc.com/api/v1/hadeeths/one/?language=ar&id="+hid,
            "arabic_payload_sha256":arhash,"urdu_payload_sha256":urhash,"retrieved_at":now()}
def sahih_gate(record):
    # Preserve and compare exact source value; no punctuation removal or AI grading.
    if record.get("grade") not in config()["hadith"]["canonical_grade_exact"]:
        raise SourceError("Hadith grade outside exact approved Sahih whitelist")
    locale=record.get("urdu_grade")
    if locale is not None and locale not in config()["hadith"]["consistent_urdu_grade_exact"]:
        raise SourceError("Urdu grade unclear or conflicts with canonical grade")
    return True
def approved_hadith(hadith_id):
    entry=rights_gate("hadeethenc")
    record=fetch_pair(hadith_id)
    sahih_gate(record)
    # API v1 has no verified edition field on documented individual response.
    # A separately reviewed, edition-pinned import is needed before release.
    raise RightsBlocked("HadeethEnc API record edition not independently pinned; no production release")
def research_hadith_probe(hadith_id):
    languages()
    record=fetch_pair(hadith_id)
    try:
        sahih_gate(record)
        verdict="PASS"
    except SourceError:
        verdict="REJECT"
    return {"id":record["id"],"dual_language_id_match":True,"reference_present":True,
            "attribution_present":True,"exact_sahih_gate":verdict,
            "canonical_grade_is_sahih_with_period":record["grade"]=="صحيح.","rights":"BLOCKED"}
