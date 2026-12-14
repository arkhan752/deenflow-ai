"""Phase 7 immutable evidence and editorial draft pipeline. No public output."""
import copy,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"research"))
from source_common import SourceError,RightsBlocked,sha
CHECKS=("quran_reference","arabic_integrity","urdu_translation_integrity","hadith_reference","grade_consistency","relationship_supported","no_unsupported_tafsir","no_unsupported_ruling","roman_urdu_clear","practical_actions_supported")
WRITER_KEYS={"status","title","introduction","understanding","actions","caption","alt_text","cta","hashtags"}
ISSUES=("critical_errors","religious_risks","language_errors","source_mismatches","safe_corrections")
class EditorialError(Exception):pass
def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(obj):return sha(canonical(obj).encode())
def config():return json.loads((ROOT/"config/editorial_config.json").read_text())
def roman(value,limit,field="editorial"):
    # Normalize only typography of original AI-authored prose, never evidence.
    if isinstance(value,str):
        value=value.translate(str.maketrans({"\u2018":"\u0027","\u2019":"\u0027","\u201c":"\u0027","\u201d":"\u0027","\u2013":"-","\u2014":"-","\u2026":"...","\u00a0":" "}))
    # ASCII/length validation is not a linguistic or religious verdict.
    if not isinstance(value,str) or not value.strip() or len(value)>limit or not re.fullmatch(r"[A-Za-z0-9 ,.!?;:'()\-]+",value) or not re.search("[A-Za-z]",value):
        raise EditorialError("Invalid original Roman Urdu field: "+field+" (length, characters or empty value)")
    if re.search(r"\b(?:https?|www|buy now|discount|affiliate)\b",value,re.I):raise EditorialError("Prohibited promotion or URL")
    return value
def list_of_strings(value,n,limit,field="list"):
    if not isinstance(value,list) or len(value)!=n:raise EditorialError("Incorrect list length")
    return [roman(x,limit,field+"["+str(i)+"]") for i,x in enumerate(value)]
def strict_json(raw):
    if isinstance(raw,dict):return raw
    if not isinstance(raw,str) or len(raw)>50000:raise EditorialError("Missing/oversized model response")
    raw=raw.strip()
    fence=re.fullmatch(r"\x60{3}(?:json)?\s*(\{[\s\S]*\})\s*\x60{3}",raw,re.I)
    if fence:raw=fence.group(1)
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise EditorialError("Duplicate JSON key")
            out[k]=v
        return out
    try:obj=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(EditorialError("Invalid JSON number")))
    except (ValueError,TypeError):raise EditorialError("Invalid model JSON") from None
    if not isinstance(obj,dict):raise EditorialError("JSON object required")
    return obj
def extract_single_json(raw):
    if isinstance(raw,dict):return raw
    try:return strict_json(raw)
    except EditorialError:
        if not isinstance(raw,str) or len(raw)>50000:raise EditorialError("Missing/oversized model response")
        dec=json.JSONDecoder();found=[];i=0;n=len(raw)
        while i<n:
            if raw[i]=="{":
                try:
                    obj,end=dec.raw_decode(raw,i)
                    if isinstance(obj,dict):
                        found.append(raw[i:end]);i=end;continue
                except ValueError:pass
            i+=1
        if len(found)!=1:raise EditorialError("Invalid model JSON") from None
        return strict_json(found[0])
def validate_writer(raw):
    d=copy.deepcopy(strict_json(raw))
    if d=={"status":"REJECT"}:raise EditorialError("Writer rejected evidence")
    if set(d)!=WRITER_KEYS or d.get("status")!="DRAFT":raise EditorialError("Unexpected writer schema")
    for k,n in (("title",80),("introduction",240),("understanding",450),("caption",700),("cta",120)):d[k]=roman(d[k],n,k)
    actions=list_of_strings(d["actions"],3,180,"actions")
    d["actions"]=actions
    if len({x.strip().casefold() for x in actions})!=3:raise EditorialError("Duplicate actions")
    d["alt_text"]=list_of_strings(d["alt_text"],5,160,"alt_text")
    tags=d["hashtags"]
    if not isinstance(tags,list) or (tags and not 3<=len(tags)<=8) or any(not isinstance(x,str) or not re.fullmatch(r"#[A-Za-z][A-Za-z0-9_]{1,39}",x) for x in tags) or len(set(x.casefold() for x in tags))!=len(tags):
        raise EditorialError("Invalid hashtags")
    return d
def validate_evidence(e,*,synthetic=False):
    if not isinstance(e,dict) or set(e)!={"kind","topic_id","topic","quran","hadith","relationship"}:raise EditorialError("Evidence shape")
    if e["kind"]!=("SYNTHETIC" if synthetic else "VERIFIED_SOURCE"):raise EditorialError("Evidence scope mismatch")
    if not isinstance(e["topic_id"],str) or not e["topic_id"]:raise EditorialError("Topic ID missing")
    roman(e["topic"],100)
    q,h,r=e["quran"],e["hadith"],e["relationship"]
    if not all(isinstance(x,dict) for x in (q,h,r)):raise EditorialError("Evidence record shape")
    for obj,fields in ((q,("id","arabic","urdu","arabic_sha256","urdu_sha256","attribution","version","source_url","source_notice")),(h,("id","urdu","urdu_sha256","canonical_id","reference","grade","attribution","version","source_url","source_notice"))):
        if any(not isinstance(obj.get(k),str) or not obj[k].strip() for k in fields):raise EditorialError("Required source metadata missing")
        for k in ("arabic","urdu"):
            if k in obj and sha(obj[k].encode())!=obj.get(k+"_sha256"):raise EditorialError("Source text hash mismatch")
    if "footnotes" not in q or q["footnotes"] is not None and not isinstance(q["footnotes"],str):raise EditorialError("Quran footnotes missing or invalid")
    if set(r)!={"kind","status","reviewed_brief","evidence_id"} or r["kind"] not in ("DIRECT","THEMATIC") or not isinstance(r["evidence_id"],str) or not r["evidence_id"]:raise EditorialError("Relationship evidence missing")
    roman(r["reviewed_brief"],600)
    if synthetic:
        if q["id"]!="FIXTURE-Q" or h["id"]!="FIXTURE-H" or h["grade"]!="FIXTURE_ONLY" or r["status"]!="SYNTHETIC_ONLY":raise EditorialError("Synthetic namespace violation")
    else:
        # Only trusted loader can authorize real records; shape is insufficient.
        if h["grade"]!="صحيح" or r["status"]!="APPROVED":raise EditorialError("Sahih or relationship gate")
        if not re.fullmatch(r"[1-9][0-9]{0,2}:[1-9][0-9]{0,2}",q["id"]):raise EditorialError("Quran reference format")
    return e
from caption_format import format_reader_caption

def assemble(e,writer,*,synthetic=False):
    validate_evidence(e,synthetic=synthetic)
    d=validate_writer(writer)
    slides=[
      {"position":1,"type":"INTRO","title":d["title"],"introduction":d["introduction"]},
      {"position":2,"type":"QURAN_EVIDENCE","record":copy.deepcopy(e["quran"])},
      {"position":3,"type":"HADITH_EVIDENCE","record":copy.deepcopy(e["hadith"])},
      {"position":4,"type":"UNDERSTANDING","relationship_kind":e["relationship"]["kind"],"text":d["understanding"]},
      {"position":5,"type":"APPLICATION","actions":copy.deepcopy(d["actions"]),"cta":d["cta"]}]
    source_credits=[{k:obj[k] for k in ("id","version","attribution","source_url","source_notice")} for obj in (e["quran"],e["hadith"])]
    return {"schema_version":"1.0","mode":"DRY_RUN","kind":e["kind"],"topic_id":e["topic_id"],"evidence_sha256":digest(e),"writer_sha256":digest(d),"slides":slides,"caption":d["caption"] if synthetic else format_reader_caption(d,e["quran"],e["hadith"]),"source_credits":source_credits,"alt_text":copy.deepcopy(d["alt_text"]),"hashtags":copy.deepcopy(d["hashtags"]),"publishable":False}
def verify_draft(e,writer,draft,*,synthetic=False):
    expected=assemble(e,writer,synthetic=synthetic)
    if canonical(expected)!=canonical(draft):raise EditorialError("Draft source, slide, or manifest integrity mismatch")
    return digest(draft)
def validate_critic(raw):
    r=strict_json(raw)
    if set(r)!={"decision","checks",*ISSUES} or r["decision"] not in ("PASS","REJECT") or not isinstance(r["checks"],dict) or set(r["checks"])!=set(CHECKS) or any(type(x) is not bool for x in r["checks"].values()):
        raise EditorialError("Invalid critic schema")
    for k in ISSUES:
        if not isinstance(r[k],list) or len(r[k])>12 or any(not isinstance(x,str) or not x.strip() or len(x)>400 for x in r[k]):raise EditorialError("Invalid critic issue list")
    passed=r["decision"]=="PASS" and all(r["checks"].values()) and not any(r[k] for k in ISSUES)
    return {"status":"CRITIC_PASS" if passed else "REJECTED","verdict":r,"human_review_required":True,"publishable":False}
def fixture():
    # Fictional nonreligious data; not actual Quran, Hadith or translations.
    a="FICTIONAL ORIGINAL A: Keep a promised meeting."
    u="FICTIONAL ORIGINAL B: Arrive at the agreed time."
    h="FICTIONAL ORIGINAL C: Notify someone if delayed."
    return {"kind":"SYNTHETIC","topic_id":"fixture-punctuality","topic":"Waqt ki pabandi",
       "quran":{"id":"FIXTURE-Q","arabic":a,"urdu":u,"arabic_sha256":sha(a.encode()),"urdu_sha256":sha(u.encode()),"footnotes":None,"attribution":"Fictional test data","version":"fixture-1","source_url":"https://example.invalid/q","source_notice":"Not scripture; software fixture only."},
       "hadith":{"id":"FIXTURE-H","canonical_id":"FIXTURE-CANON","urdu":h,"urdu_sha256":sha(h.encode()),"reference":"FICTIONAL REFERENCE","grade":"FIXTURE_ONLY","attribution":"Fictional test data","version":"fixture-1","source_url":"https://example.invalid/h","source_notice":"Not scripture; software fixture only."},
       "relationship":{"kind":"THEMATIC","status":"SYNTHETIC_ONLY","reviewed_brief":"Dono farzi misaalon mein waqt ki pabandi aur doosre ko ittila dene ka mushtarka mauzu hai.","evidence_id":"FIXTURE-EVIDENCE"}}
def fixture_writer():
    return {"status":"DRAFT","title":"Waqt ki pabandi","introduction":"Waqt par pahunchne ki aadat banayein.","understanding":"In farzi misaalon ka mushtarka pehlu waqt ka khayal aur doosron ko ittila dena hai.","actions":["Pehle se waqt tay karein.","Waqt par rawana hon.","Der ho to ittila dein."],"caption":"Waqt ki pabandi aur doosron ke waqt ka khayal rakhein.","alt_text":["Mauzu ka taaruf","Pehli farzi misaal","Doosri farzi misaal","Mushtarka pehlu","Teen amali qadam"],"cta":"Aaj se waqt ka khayal rakhein.","hashtags":["#Waqt","#Pabandi","#AchiAadat"]}
def fixture_critic():
    return {"decision":"PASS","checks":dict.fromkeys(CHECKS,True),**{k:[] for k in ISSUES}}
