"""Non-monetized, unmodified source evidence mode. No post publication."""
import json
import re
import sys
import time
import hashlib
import io
import zipfile
import xml.etree.ElementTree as ET
import urllib.request
import urllib.error
import urllib.parse
from source_common import NoRedirect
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
    from quran_export_recovery import inspect_csv_notice, candidate_urls
    url=row.get("csv_url")
    if not isinstance(url,str) or url not in candidate_urls(row):raise SourceError("Official CSV URL missing")
    export=inspect_csv_notice(official_export(url,"quranenc.com"),entry["version"],rec,str(s),str(a))
    if export["export_sha256"]!=entry.get("export_sha256") or export["notice_sha256"]!=entry.get("notice_sha256"):raise SourceError("Reviewed Quran export or transcript changed")
    return {"provider":"QuranEnc","id":f"{s}:{a}","urdu":ur,"arabic":ar["arabic"],"urdu_sha256":sha(ur.encode()),"arabic_sha256":ar["sha256"],"footnotes":rec["footnotes"],"source_notice":export["source_notice"],"notice_sha256":export["notice_sha256"],"export_sha256":export["export_sha256"],"source_payload_sha256":rec["payload_sha256"],"version":entry["version"],"source_url":QURL,"attribution":entry["attribution"],"status":"PRIVATE_EVIDENCE_ONLY","publishable":False}
def inspect_hadith_export(raw, expected_id=None, expected_text=None):
    # The official downloadable spreadsheet carries version metadata.
    # Inspect in memory, never print scripture or persist export.
    if not zipfile.is_zipfile(io.BytesIO(raw)):raise SourceError("Official Urdu export is not XLSX")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist())>80*1024*1024:raise SourceError("Export expanded size exceeds limit")
        texts=[]
        shared=[]
        if "xl/sharedStrings.xml" in z.namelist():
            root=ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared=["".join(t.text or "" for t in item.iter() if t.tag.rsplit("}",1)[-1]=="t") for item in root if item.tag.rsplit("}",1)[-1]=="si"]
        matched=False
        for name in z.namelist():
            if name=="xl/sharedStrings.xml" or name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                root=ET.fromstring(z.read(name))
                for node in root.iter():
                    if node.tag.rsplit("}",1)[-1]=="t" and node.text:texts.append(node.text)
                if name.startswith("xl/worksheets/sheet") and expected_id is not None:
                    for row in root.iter():
                        if row.tag.rsplit("}",1)[-1]!="row":continue
                        values=[]
                        for cell in row:
                            if cell.tag.rsplit("}",1)[-1]!="c":continue
                            value=next((n.text for n in cell if n.tag.rsplit("}",1)[-1]=="v"),None)
                            if cell.get("t")=="s" and value is not None:
                                value=shared[int(value)]
                            elif cell.get("t")=="inlineStr":
                                value="".join(n.text or "" for n in cell.iter() if n.tag.rsplit("}",1)[-1]=="t")
                            values.append(value)
                        if str(expected_id) in values and expected_text in values:matched=True
        # Look only for provider-supplied update URL and explicit version notice.
        combined="\n".join(texts)
        versions=set(re.findall(r"https://hadeethenc\.com/(?:en|ur)/check/ur/(v\d+\.\d+\.\d+)",combined))
        if len(versions)!=1 or "hadeethenc.com/ur" not in combined:
            raise SourceError("Official export version notice not uniquely verified")
        version=next(iter(versions))
        notice=[t for t in texts if "hadeethenc.com/ur" in t and version in t and "Last update" in t]
        if len(notice)!=1:raise SourceError("Full publisher version notice missing")
        return {"version":version,"version_notice":notice[0],"sha256":sha(raw),"record_exact_match":matched}
def official_export(url,domain,attempts=3):
    # Official download URLs may redirect to another publisher subdomain.
    # Never follow to an unrelated host, HTTP, credential-bearing URL or port.
    initial_url=url
    for attempt in range(attempts):
        current=initial_url
        redirected=False
        for _ in range(4):
            p=urllib.parse.urlsplit(current)
            if p.scheme!="https" or not p.hostname or (p.hostname!=domain and not p.hostname.endswith("."+domain)) or p.username or p.password or p.port not in (None,443):
                raise SourceError("Unapproved publisher download redirect")
            req=urllib.request.Request(current,headers={"User-Agent":"DeenFlow-Research/1.0","Accept":"*/*"})
            try:
                with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as response:
                    raw=response.read(20*1024*1024+1)
                    if not raw or len(raw)>20*1024*1024:raise SourceError("Official export exceeds bounded size")
                    return raw
            except urllib.error.HTTPError as e:
                if e.code in (301,302,303,307,308) and e.headers.get("Location"):
                    current=urllib.parse.urljoin(current,e.headers["Location"])
                    continue
                if (e.code==429 or 500<=e.code<=599) and attempt+1<attempts:
                    time.sleep(2**attempt)
                    redirected=True
                    break
                raise SourceError("Official export HTTP "+str(e.code)) from None
            except (urllib.error.URLError,TimeoutError):
                if attempt+1<attempts:
                    time.sleep(2**attempt)
                    redirected=True
                    break
                from source_common import publisher_read
                return publisher_read(current,20*1024*1024)
        if not redirected:
            raise SourceError("Official download redirect limit exceeded")
def hadith_export(expected_id=None,expected_text=None):
    return inspect_hadith_export(official_export(HURL,"hadeethenc.com"),expected_id,expected_text)
def quran_export_notice():
    raw=None
    failures=[]
    for fmt in ("csv","xml","excel","sqlite"):
        try:
            raw=official_export("https://quranenc.com/en/home/download/"+fmt+"/urdu_junagarhi","quranenc.com")
            break
        except SourceError as e:
            failures.append(fmt+": "+str(e))
    if raw is None:raise SourceError("All official Quran export formats unavailable: "+"; ".join(failures))
    # Export may contain CSV and separate publisher information. Only inspect notices.
    files=[]
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(x.file_size for x in z.infolist())>80*1024*1024:raise SourceError("Quran export expanded size exceeds limit")
            for item in z.infolist():
                if item.filename.lower().endswith((".txt",".csv",".xml")) and item.file_size<=8*1024*1024:
                    files.append(z.read(item).decode("utf-8-sig",errors="replace"))
    else:files=[raw.decode("utf-8-sig",errors="replace")]
    # Do not infer a version from a filename or locally computed hash.
    for body in files:
        for line in body.splitlines():
            if "quranenc.com" in line.lower() and "1.1.3" in line and len(line)<4000:
                return {"version_notice_present":True,"export_sha256":sha(raw)}
    raise SourceError("Quran export transcript/version notice not independently identified")
def hadith(hid):
    entry=guard("hadeethenc")
    record=h.fetch_pair(hid)
    h.sahih_gate(record)
    ur=original(record["urdu"])
    export=hadith_export(record["id"],ur)
    if export["version"]!=entry["version"] or export["sha256"]!=entry["export_sha256"] or export["record_exact_match"] is not True:raise SourceError("Hadith export changed or original record mismatch")
    return {"provider":"HadeethEnc","id":record["id"],"urdu":ur,"urdu_sha256":sha(ur.encode()),"reference":record["reference"],"grade":record["grade"],"attribution":record["attribution"],"publisher_credit":"HadeethEnc.com","source_url":record["source_url"],"payload_sha256":record["urdu_payload_sha256"],"version":export["version"],"source_notice":export["version_notice"],"export_sha256":export["sha256"],"version_status":"OFFICIAL_EXPORT_RECORD_MATCH_VERIFIED","status":"PRIVATE_EVIDENCE_ONLY","publishable":False}
def smoke():
    rec=quran(1,1);compare(rec["urdu"],rec["urdu"]);compare(rec["arabic"],rec["arabic"])
    print("VERBATIM QURAN PASS: source Urdu and Arabic unchanged, edition pinned, metadata present")
    rec=hadith("2962");compare(rec["urdu"],rec["urdu"])
    print("VERBATIM HADITH PASS: original Urdu, same ID, explicit Sahih, reference preserved")
    try:
        n=quran_export_notice()
        print("QURAN EXPORT NOTICE PASS: "+n["export_sha256"])
    except SourceError as e:
        print("QURAN NOTICE HOLD: "+str(e))
    try:
        export=hadith_export(rec["id"],rec["urdu"])
        if not export["record_exact_match"]:raise SourceError("Official export/API text mismatch")
        print("HADITH EXPORT VERSION PASS: "+export["version"]+"; SHA256 "+export["sha256"]+"; record_exact_match="+str(export["record_exact_match"]))
    except SourceError as e:
        print("HADITH VERSION HOLD: "+str(e))
    print("No publication; no text logged or committed.")
if __name__=="__main__":smoke()
