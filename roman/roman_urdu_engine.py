"""Phase 5: deterministic Urdu-to-Latin transliteration; never an AI translation."""
import datetime
import json
import os
import re
import unicodedata
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"research"))
from source_common import SourceError,RightsBlocked,rights_gate,sha,now
import quran_source
import hadith_source

ENGINE_VERSION="1.0.0"
ROMAN_WORD=re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*\Z",re.ASCII)
PUNCT={"،":",","۔":".","؟":"?","؛":";",",":",",".":".","?":"?","!":"!",";":";",":":":","(":"(",")":")",'"':'"',"-":"-"}
DIGITS={chr(0x6f0+i):str(i) for i in range(10)}
DIGITS.update({chr(0x660+i):str(i) for i in range(10)})
DIGITS.update({str(i):str(i) for i in range(10)})
class ReviewRequired(SourceError):
    pass

def _is_urdu_letter(c):
    return "\u0600"<=c<="\u06ff" and unicodedata.category(c).startswith("L")
def _is_mark(c):
    return "\u0600"<=c<="\u06ff" and unicodedata.category(c).startswith("M")

def tokenize(text):
    """Preserve code points/order and whitespace; unsupported script or control holds."""
    if not isinstance(text,str) or not text or len(text)>20000:
        raise ReviewRequired("Invalid or oversized source text")
    out=[];i=0
    while i<len(text):
        c=text[i]
        if _is_urdu_letter(c):
            start=i;i+=1
            while i<len(text) and (_is_urdu_letter(text[i]) or _is_mark(text[i])):
                i+=1
            out.append(("word",text[start:i]))
        elif c in DIGITS:
            start=i;i+=1
            while i<len(text) and text[i] in DIGITS:i+=1
            out.append(("digits",text[start:i]))
        elif c in PUNCT:
            out.append(("punct",c));i+=1
        elif c in " \t\r\n":
            out.append(("space",c));i+=1
        else:
            raise ReviewRequired("Unsupported character or script in source")
    if not any(kind=="word" for kind,_ in out):
        raise ReviewRequired("No Urdu words found")
    return out

def _profile_map(profile):
    if not isinstance(profile,dict) or profile.get("schema_version")!=1:
        raise ReviewRequired("Mapping profile schema invalid")
    entries=profile.get("entries")
    if not isinstance(entries,list) or not entries or len(entries)>200000:
        raise ReviewRequired("Mapping profile empty or oversized")
    result={}
    for row in entries:
        if not isinstance(row,dict):raise ReviewRequired("Invalid mapping entry")
        u,r=row.get("urdu"),row.get("roman")
        if not isinstance(u,str) or u in result or tokenize(u)!=[("word",u)]:
            raise ReviewRequired("Duplicate or invalid Urdu mapping token")
        if row.get("status")=="AMBIGUOUS":
            if r is not None:raise ReviewRequired("Ambiguous token must not have a guess")
            result[u]=None
        elif row.get("status")=="REVIEWED" and isinstance(r,str) and ROMAN_WORD.fullmatch(r) and isinstance(row.get("evidence_id"),str) and row["evidence_id"].strip():
            result[u]=r
        else:raise ReviewRequired("Mapping entry lacks reviewed spelling evidence")
    return result

def _render(text,mapping):
    """Pure internal helper; no source retrieval, external API or release."""
    tokens=tokenize(text)
    result=[];alignment=[];word_index=0
    for kind,raw in tokens:
        if kind=="word":
            roman=mapping.get(raw)
            if not isinstance(roman,str) or not ROMAN_WORD.fullmatch(roman):
                raise ReviewRequired("Unknown or ambiguous word at index "+str(word_index+1))
            word_index+=1
            alignment.append({"position":word_index,"source_sha256":sha(raw.encode()),"roman":roman})
        elif kind=="digits":roman="".join(DIGITS[c] for c in raw)
        elif kind=="punct":roman=PUNCT[raw]
        else:roman=raw
        result.append(roman)
    return "".join(result),alignment

def verify_alignment(text,roman,alignment,mapping):
    expected,expected_alignment=_render(text,mapping)
    if roman!=expected or alignment!=expected_alignment:
        raise ReviewRequired("Word order, spelling, addition, deletion or punctuation mismatch")
    if any(ord(c)>127 for c in roman):
        raise ReviewRequired("Non-Latin output")
    return len(expected_alignment)

def _date(value):
    try:
        d=datetime.date.fromisoformat(value)
        if d.isoformat()!=value:raise ValueError()
        return d
    except (TypeError,ValueError):
        raise ReviewRequired("Invalid review date") from None

def load_approved_profile():
    master=json.loads((ROOT/"config/master_rules.json").read_text(encoding="utf-8"))
    policy=master["transliteration"]
    cfg=json.loads((ROOT/"config/roman_urdu_config.json").read_text(encoding="utf-8"))
    pin=cfg["profile"]
    if (policy.get("mode")!="DETERMINISTIC_RULE_BASED_ONLY" or policy.get("ai_generation_allowed") is not False or
        policy.get("profile_approval_status")!="APPROVED" or pin.get("status")!="APPROVED" or
        not pin.get("id") or policy.get("approved_mapping_profile_id")!=pin["id"] or
        not isinstance(pin.get("sha256"),str) or not re.fullmatch("[0-9a-f]{64}",pin["sha256"]) or
        not pin.get("reviewer_id") or not pin.get("evidence_id")):
        raise ReviewRequired("Human-reviewed mapping profile not approved")
    today=datetime.datetime.now(datetime.timezone.utc).date()
    if not _date(pin.get("reviewed_on"))<=today<=_date(pin.get("review_due_on")):
        raise ReviewRequired("Mapping profile review expired or future-dated")
    path=os.environ.get("DEENFLOW_ROMAN_PROFILE_PATH")
    if not path:raise ReviewRequired("Private mapping file unavailable")
    try:
        with open(path,"rb") as f:raw=f.read(32*1024*1024+1)
        if len(raw)>32*1024*1024 or sha(raw)!=pin["sha256"]:
            raise ReviewRequired("Mapping profile hash mismatch")
        profile=json.loads(raw)
    except (OSError,ValueError):
        raise ReviewRequired("Private profile cannot be read") from None
    if any(profile.get(k)!=pin[k] for k in ("id","version","reviewer_id","evidence_id","reviewed_on","review_due_on")):
        raise ReviewRequired("Mapping profile metadata mismatch")
    return _profile_map(profile),pin

def current_rights(provider):
    entry=rights_gate(provider)
    registry=json.loads((ROOT/"config/source_rights_registry.json").read_text(encoding="utf-8"))
    rows=[r for r in registry["sources"] if r.get("source_id")==entry["source_id"]]
    today=datetime.datetime.now(datetime.timezone.utc).date()
    if len(rows)!=1 or not entry.get("reviewer_id") or not entry.get("review_due_on") or any(rows[0].get(k)!=entry.get(k) for k in ("reviewer_id","review_due_on","commercial_permission")):
        raise RightsBlocked("Source approval review metadata missing or inconsistent")
    if _date(entry["review_due_on"])<today:
        raise RightsBlocked("Source rights review expired")
    # No automatic commercialization. Explicit commercial scope is required if later enabled.
    master=json.loads((ROOT/"config/master_rules.json").read_text(encoding="utf-8"))
    if master["publishing"].get("monetization_enabled") and entry.get("commercial_permission")!="APPROVED":
        raise RightsBlocked("Commercial permission unconfirmed")
    return entry

def build_candidate(provider,reference):
    """Only accepts reference IDs, not arbitrary supplied translation text."""
    if provider not in ("quranenc","hadeethenc"):
        raise RightsBlocked("Source not supported")
    entry=current_rights(provider) # must happen before profile, fetch or review
    mapping,pin=load_approved_profile()
    if provider=="quranenc":
        if not isinstance(reference,str) or not re.fullmatch(r"[1-9][0-9]{0,2}:[1-9][0-9]{0,2}",reference):
            raise ReviewRequired("Invalid Quran reference")
        record=quran_source.translation(*reference.split(":"))
        text=record["translation"]
        if record.get("source")!=entry or record.get("id")!=reference:
            raise ReviewRequired("Verified source record mismatch")
        payload_hash=record["payload_sha256"]
    else:
        # Existing Phase 4 connector is deliberately blocked until edition pinning.
        record=hadith_source.approved_hadith(reference)
        text=record["urdu"]
        if record.get("source")!=entry or record.get("id")!=reference or record.get("grade")!="صحيح":
            raise ReviewRequired("Verified Hadith source record mismatch")
        payload_hash=record["urdu_payload_sha256"]
    roman,alignment=_render(text,mapping)
    count=verify_alignment(text,roman,alignment,mapping)
    audit={"provider":provider,"reference":reference,"source_id":entry["source_id"],
           "edition":entry["edition"],"version":entry["version"],"translator":entry["translator"],
           "publisher":entry["publisher"],"attribution":entry["attribution"],"source_url":entry["source_url"],
           "rights_evidence_id":entry["evidence_id"],"payload_sha256":payload_hash,
           "urdu_sha256":sha(text.encode()),"roman_sha256":sha(roman.encode()),
           "profile_id":pin["id"],"profile_version":pin["version"],"profile_sha256":pin["sha256"],
           "engine_version":ENGINE_VERSION,"word_count":count,"created_at":now()}
    # Private candidate only. Never return publishing approval.
    return {"status":"REVIEW_REQUIRED","urdu":text,"roman":roman,"alignment":alignment,
            "audit":audit,"publishable":False}
