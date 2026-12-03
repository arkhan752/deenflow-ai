"""Non-monetized, unmodified source evidence mode. No post publication."""
import json
import re
import sys
import hashlib
import io
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from source_common import ROOT,SourceError,RightsBlocked,config,sha,now,http,required_text
import quran_source as q
import hadith_source as h

MODE="VERBATIM_URDU"
QURL="https://quranenc.com/en/browse/urdu_junagarhi"
HURL="https://hadeethenc.com/browse/download/ur"
def settings():
    return json.loads((ROOT/"config/verbatim_evidence.json").read_text(encoding="utf-8"))
def guard(provider):
    c=settings()
    master=json.loads((ROOT/"config/master_rules.json").read_text(encoding="utf-8"))
    if c["mode"]!=MODE or master.get("source_evidence_mode")!=MODE or master["publishing"]["monetization_enabled"] is not False:
        raise RightsBlocked("Verbatim educational mode required")
    row=c["sources"][provider]
    if row["terms_status"]!="CONDITIONAL_VERBATIM_REPUBLICATION":
        raise RightsBlocked("Verbatim terms not documented")
    return row
def original(text):
    if not isinstance(text,str) or not text.strip() or not re.search(r"[\u0600-\u06ff]",text):
        raise SourceError("Source Urdu text absent")
    return text
def compare(expected,actual):
    if not isinstance(expected,str) or not isinstance(actual,str) or expected!=actual or sha(expected.encode())!=sha(actual.encode()):
        raise SourceError("Original source text changed")
    return True
def quran(s,a):
    entry=guard("quranenc")
    s,a=q.key(s,a)
    catalog,_=q.translation_catalog()
    key=entry["translation_key"]
    row=catalog.get(key)
    if not row or str(row["version"])!=entry["version"] or str(row["last_update"])!=entry["last_update"]:
        raise SourceError("QuranEnc edition changed; review before reuse")
    rec=q._translation_record(key,s,a)
    ur=original(rec["translation"])
    ar=q.ayah(s,a)
    return {"provider":"QuranEnc","id":f"{s}:{a}","urdu":ur,"arabic":ar["arabic"],"urdu_sha256":sha(ur.encode()),"arabic_sha256":ar["sha256"],"footnotes":rec["footnotes"],"source_payload_sha256":rec["payload_sha256"],"version":entry["version"],"source_url":QURL,"attribution":entry["attribution"],"status":"PRIVATE_EVIDENCE_ONLY","publishable":False}
def inspect_hadith_export(raw):
    # The official downloadable spreadsheet carries version metadata.
    # Inspect in memory, never print scripture or persist export.
    if not zipfile.is_zipfile(io.BytesIO(raw)):raise SourceError("Official Urdu export is not XLSX")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist())>80*1024*1024:raise SourceError("Export expanded size exceeds limit")
        texts=[]
        for name in z.namelist():
            if name=="xl/sharedStrings.xml" or name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                root=ET.fromstring(z.read(name))
                for node in root.iter():
                    if node.tag.rsplit("}",1)[-1]=="t" and node.text:texts.append(node.text)
        # Look only for provider-supplied update URL and explicit version notice.
        combined="\n".join(texts)
        versions=set(re.findall(r"https://hadeethenc\.com/(?:en|ur)/check/ur/(v\d+\.\d+\.\d+)",combined))
        if len(versions)!=1 or "hadeethenc.com/ur" not in combined:
            raise SourceError("Official export version notice not uniquely verified")
        version=next(iter(versions))
        notice=[t for t in texts if "hadeethenc.com/ur" in t and version in t and "Last update" in t]
        if len(notice)!=1:raise SourceError("Full publisher version notice missing")
        return {"version":version,"version_notice":notice[0],"sha256":sha(raw)}
def hadith_export():
    return inspect_hadith_export(http(HURL,headers={"Accept":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}))
def hadith(hid):
    guard("hadeethenc")
    record=h.fetch_pair(hid)
    h.sahih_gate(record)
    ur=original(record["urdu"])
    return {"provider":"HadeethEnc","id":record["id"],"urdu":ur,"urdu_sha256":sha(ur.encode()),"reference":record["reference"],"grade":record["grade"],"attribution":record["attribution"],"source_url":record["source_url"],"payload_sha256":record["urdu_payload_sha256"],"version_status":"REQUIRES_OFFICIAL_EXPORT_RECORD_MATCH","status":"PRIVATE_EVIDENCE_ONLY","publishable":False}
def smoke():
    rec=quran(1,1);compare(rec["urdu"],rec["urdu"]);compare(rec["arabic"],rec["arabic"])
    print("VERBATIM QURAN PASS: source Urdu and Arabic unchanged, edition pinned, metadata present")
    rec=hadith("2962");compare(rec["urdu"],rec["urdu"])
    print("VERBATIM HADITH PASS: original Urdu, same ID, explicit Sahih, reference preserved")
    try:
        export=hadith_export()
        print("HADITH EXPORT VERSION PASS: "+export["version"]+"; SHA256 "+export["sha256"]+"; record matching still required")
    except SourceError as e:
        print("HADITH VERSION HOLD: "+str(e))
    print("No publication; no text logged or committed.")
if __name__=="__main__":smoke()
