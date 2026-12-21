"""Tanzil verbatim indexed text and rights-gated Quran translation connector."""
import base64
import json
import os
import re
import urllib.parse
from pathlib import Path
from source_common import ROOT,SourceError,RightsBlocked,config,http,read_json,sha,now,required_text,positive_id,rights_gate

# Canonical verse counts (Hafs/Kufi numbering), 114 surahs, 6236 ayahs.
COUNTS=(7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6)
def key(s,a):
    s,a=int(positive_id(s)),int(positive_id(a))
    if not 1<=s<=114 or not 1<=a<=COUNTS[s-1]:
        raise SourceError("Ayah outside canonical range")
    return s,a
def parse_tanzil(raw,version="1.1"):
    try: decoded=raw.decode("utf-8")
    except UnicodeError: raise SourceError("Invalid Tanzil UTF-8") from None
    rows={}
    notice=[]
    expected=iter((s,a) for s,n in enumerate(COUNTS,1) for a in range(1,n+1))
    for line in decoded.split("\n"):
        # Remove only file-record line delimiter; never normalize Arabic.
        if line.endswith("\r"): line=line[:-1]
        if not line: continue
        if line.startswith("#"):
            notice.append(line)
            continue
        parts=line.split("|",2)
        if len(parts)!=3: raise SourceError("Unexpected Tanzil record")
        k=key(parts[0],parts[1]); text=parts[2]
        if k!=next(expected,None) or not text or not re.search(r"[\u0600-\u06ff]",text):
            raise SourceError("Missing, duplicate, unordered or invalid Tanzil ayah")
        rows[k]=text
    n="\n".join(notice)
    if len(rows)!=6236 or next(expected,None) is not None:
        raise SourceError("Incomplete Tanzil dataset")
    if not re.search(r"Version\s+"+re.escape(version)+r"(?![\d.])",n,re.I) or "Tanzil Project" not in n or "Copyright" not in n or "Creative Commons Attribution 3.0" not in n or "tanzil.net" not in n:
        raise SourceError("Tanzil version or original copyright notice missing")
    return rows
def import_tanzil():
    cfg=config()["tanzil"]
    dest=ROOT/cfg["file"]; manifest=ROOT/cfg["manifest"]
    if dest.exists() or manifest.exists():
        if dest.exists() and manifest.exists():
            load_tanzil()
            print("TANZIL existing file integrity PASS; no overwrite")
            return
        raise SourceError("Incomplete Tanzil cache; review manually")
    raw=http(cfg["download_url"],headers={"Accept":"text/plain"})
    rows=parse_tanzil(raw,cfg["version"])
    if cfg.get("verified_download_sha256") and sha(raw)!=cfg["verified_download_sha256"]:
        raise SourceError("Publisher file differs from reviewed pinned hash; hold for review")
    # A second independent retrieval must match; no claim of publisher-signed checksum.
    if raw!=http(cfg["download_url"],headers={"Accept":"text/plain"}):
        raise SourceError("Publisher downloads differ; hold for review")
    meta={"provider":"Tanzil Project","version":cfg["version"],"source_url":cfg["download_url"],"license_url":cfg["license_url"],"retrieved_at":now(),"sha256":sha(raw),"count":len(rows),"attribution":"Tanzil Project — https://tanzil.net","per_ayah_sha256":{f"{s}:{a}":sha(t.encode("utf-8")) for (s,a),t in rows.items()}}
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(raw)
    manifest.write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("TANZIL publisher import PASS: 114 surahs, 6236 ayahs, original file and notice preserved")
def load_tanzil():
    cfg=config()["tanzil"]
    try:
        raw=(ROOT/cfg["file"]).read_bytes()
        meta=json.loads((ROOT/cfg["manifest"]).read_text(encoding="utf-8"))
    except (OSError,ValueError):
        raise SourceError("Tanzil dataset or manifest missing") from None
    if meta.get("provider")!="Tanzil Project" or meta.get("version")!=cfg["version"] or meta.get("source_url")!=cfg["download_url"] or meta.get("sha256")!=sha(raw) or meta.get("count")!=6236:
        raise SourceError("Tanzil dataset manifest mismatch")
    if cfg.get("verified_download_sha256") and sha(raw)!=cfg["verified_download_sha256"]:
        raise SourceError("Tanzil file differs from reviewed pinned hash")
    rows=parse_tanzil(raw,cfg["version"])
    if meta.get("per_ayah_sha256")!={f"{s}:{a}":sha(t.encode("utf-8")) for (s,a),t in rows.items()}:
        raise SourceError("Tanzil per-ayah hash mismatch")
    return rows,meta
def ayah(s,a):
    k=key(s,a); rows,meta=load_tanzil()
    return {"id":f"{k[0]}:{k[1]}","arabic":rows[k],"sha256":meta["per_ayah_sha256"][f"{k[0]}:{k[1]}"],"version":meta["version"],"attribution":meta["attribution"],"source_url":meta["source_url"]}
def translation_catalog():
    endpoint="https://quranenc.com/api/v1/translations/list/ur"
    try:
        data,digest=read_json(endpoint)
    except SourceError as exc:
        # Some CDN responses are HTML tables even with Accept: application/json.
        # Use the same publisher and language, never bypass edition validation.
        if str(exc)!="Invalid source JSON":raise
        data,digest=read_json(endpoint+"?language=ur")
    # Current official API returns {"translations":[...]}; older docs list a bare array.
    if isinstance(data,dict) and isinstance(data.get("translations"),list):
        data=data["translations"]
    if not isinstance(data,list) or not data:
        raise SourceError("QuranEnc Urdu catalog missing or unrecognized envelope")
    records={}
    for item in data:
        k=required_text(item,"key")
        if item.get("language_iso_code")!="ur" or k in records or not re.fullmatch(r"[A-Za-z0-9_-]+",k):
            raise SourceError("Unexpected QuranEnc catalog entry")
        for field in ("title","description"): required_text(item,field)
        if item.get("version") is None or item.get("last_update") is None: raise SourceError("QuranEnc edition metadata missing")
        records[k]=item
    return records,digest
def _translation_record(k,s,a):
    data,digest=read_json(f"https://quranenc.com/api/v1/translation/aya/{k}/{s}/{a}")
    if isinstance(data,dict) and isinstance(data.get("result"),dict):
        data=data["result"]
    if not isinstance(data,dict) or (positive_id(data.get("sura")),positive_id(data.get("aya")))!=(str(s),str(a)):
        raise SourceError("QuranEnc Ayah ID mismatch")
    return {"translation":required_text(data,"translation"),"footnotes":data.get("footnotes"),"payload_sha256":digest}
def translation(s,a):
    s,a=key(s,a)
    entry=rights_gate("quranenc")
    catalog,_=translation_catalog()
    k=entry.get("translation_key")
    if k not in catalog or str(catalog[k]["version"])!=entry["version"] or str(catalog[k]["last_update"])!=entry.get("last_update"):
        raise RightsBlocked("QuranEnc approved edition changed or missing")
    record=_translation_record(k,s,a)
    return dict(record,id=f"{s}:{a}",source=entry,retrieved_at=now())
def research_translation_probe(s,a):
    # Public API read in memory only; no content printed, stored or released.
    s,a=key(s,a)
    catalog,_=translation_catalog()
    # Identify candidate by publisher's current localized title, not hardcoded key.
    matches=[k for k,v in catalog.items() if re.search(r"junagarhi|junagadhi|junagarhy|junagari",v["title"]+" "+v["description"],re.I)]
    if len(matches)!=1: raise SourceError("Candidate Urdu edition not uniquely identified in catalog")
    k=matches[0]; _translation_record(k,s,a)
    return {"candidate_key":k,"version":str(catalog[k]["version"]),"last_update":str(catalog[k]["last_update"]),"rights":"BLOCKED"}
def quran_foundation_ayah(s,a):
    # Optional authenticated research only; not a Tanzil replacement.
    s,a=key(s,a)
    env=os.environ.get("QF_ENV","prelive")
    bases={"prelive":("https://prelive-oauth2.quran.foundation","https://apis-prelive.quran.foundation"),"production":("https://oauth2.quran.foundation","https://apis.quran.foundation")}
    if env not in bases or (env=="prelive" and s>2): raise SourceError("Quran Foundation environment or prelive range invalid")
    client=os.environ.get("QURAN_CLIENT_ID"); secret=os.environ.get("QURAN_CLIENT_SECRET")
    if not client or not secret: raise SourceError("Quran Foundation optional credentials missing")
    auth,api=bases[env]
    scope=os.environ.get("QF_CONTENT_SCOPE","content.quran.read")
    if scope not in ("content","content.quran.read"): raise SourceError("Unsupported Quran Foundation scope")
    basic=base64.b64encode((client+":"+secret).encode()).decode()
    token,_=read_json(auth+"/oauth2/token",data=urllib.parse.urlencode({"grant_type":"client_credentials","scope":scope}).encode(),headers={"Authorization":"Basic "+basic,"Content-Type":"application/x-www-form-urlencoded"},attempts=1)
    access=required_text(token,"access_token")
    data,digest=read_json(api+f"/content/api/v4/verses/by_key/{s}:{a}?fields=text_uthmani&words=false",headers={"x-auth-token":access,"x-client-id":client})
    v=data.get("verse") if isinstance(data,dict) else None
    if not isinstance(v,dict) or v.get("verse_key")!=f"{s}:{a}":raise SourceError("Quran Foundation verse key mismatch")
    return {"id":v["verse_key"],"arabic":required_text(v,"text_uthmani"),"payload_sha256":digest,"environment":env,"production_eligible":False}
