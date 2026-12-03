"""Read current provider-advertised exports, not guessed download paths."""
import csv,io,json,re,sqlite3,tempfile,zipfile,sys
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from source_common import SourceError,sha
from quran_source import translation_catalog,_translation_record
from verbatim_source import official_export,settings

def candidate_urls(row):
    urls=[]
    for k in ("csv_url","xml_url","excel_url","xlsx_url","database_url","sqlite_url"):
        url=row.get(k)
        if isinstance(url,str):
            p=urlsplit(url)
            if p.scheme=="https" and p.hostname in ("quranenc.com","old.quranenc.com","new.quranenc.com") and not p.username and not p.password and p.port in (None,443):
                urls.append(url)
    # Links observed in the provider's old official catalog.
    urls.extend("https://old.quranenc.com/en/home/download/"+f+"/urdu_junagarhi" for f in ("csv","xml","excel"))
    return list(dict.fromkeys(urls))[:6]

def inspect(raw,version,expected):
    # Match the actual source notice, never construct a missing copyright statement.
    texts=[];matched=False
    def handle(name,blob):
        nonlocal matched
        if name.lower().endswith((".txt",".csv",".xml",".json",".md")):
            try:t=blob.decode("utf-8-sig")
            except UnicodeError:return
            if name.lower().endswith(".csv"):
                for row in csv.reader(io.StringIO(t)):
                    if expected in row and "1" in row:matched=True
            elif name.lower().endswith(".xml"):
                try:
                    tree=ET.fromstring(t)
                    for node in tree.iter():
                        if expected in [child.text for child in node] and "1" in [child.text for child in node]:matched=True
                except ET.ParseError:pass
            # Only small standalone metadata files or individual notice lines.
            texts.extend(line for line in t.splitlines() if len(line)<4000)
        elif blob.startswith(b"SQLite format 3\x00"):
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/"source.sqlite";p.write_bytes(blob)
                db=sqlite3.connect(p.as_uri()+"?mode=ro&immutable=1",uri=True)
                try:
                    db.execute("PRAGMA trusted_schema=OFF")
                    for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                        if not re.fullmatch("[A-Za-z0-9_]+",table):continue
                        cols=[x[1] for x in db.execute('PRAGMA table_info("'+table+'")')]
                        if len(cols)>40:continue
                        for row in db.execute('SELECT * FROM "'+table+'" LIMIT 10000'):
                            vals=[str(x) for x in row if x is not None]
                            if expected in vals and "1" in vals:matched=True
                            if re.search("meta|info|copyright|license|version|about",table,re.I):
                                texts.extend(x for x in vals if len(x)<4000)
                                texts.append(" | ".join(vals))
                finally:db.close()
    if zipfile.is_zipfile(io.BytesIO(raw)):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>80*1024*1024:raise SourceError("Export too large")
            for i in z.infolist():
                if not i.is_dir() and i.file_size<=20*1024*1024:handle(i.filename,z.read(i))
    elif raw.startswith(b"SQLite format 3\x00"):handle("source.sqlite",raw)
    else:handle("source.csv",raw)
    # Source notice must explicitly identify version, source, and rights/attribution.
    candidates=[t for t in texts if "quranenc.com" in t.lower() and version in t and re.search("copyright|publisher|حقوق|ناشر|version|transcript",t,re.I)]
    if not candidates:raise SourceError("No explicit provider version/attribution notice identified")
    notice="\n".join(dict.fromkeys(candidates))
    if len(notice)>16000:raise SourceError("Ambiguous notice")
    if not matched:raise SourceError("Export notice found but sample text match not established")
    return {"export_sha256":sha(raw),"notice_sha256":sha(notice.encode()),"record_exact_match":True}

def run():
    entry=settings()["sources"]["quranenc"]
    cat,_=translation_catalog();row=cat[entry["translation_key"]]
    if str(row["version"])!=entry["version"]:raise SourceError("Quran edition changed")
    rec=_translation_record(entry["translation_key"],1,1)
    print("QURAN_CATALOG_VERSION_PASS "+entry["version"],flush=True)
    for url in candidate_urls(row):
        try:
            raw=official_export(url,"quranenc.com")
            result=inspect(raw,entry["version"],rec["translation"])
            print("QURAN_NOTICE_VERIFIED "+json.dumps(result),flush=True)
            return result
        except (SourceError,ValueError,sqlite3.Error,zipfile.BadZipFile,csv.Error) as e:
            reason=str(e) if isinstance(e,SourceError) else type(e).__name__
            print("QURAN_EXPORT_ATTEMPT "+urlsplit(url).hostname+" "+reason,flush=True)
    print("QURAN_NOTICE_HOLD: no publisher export notice and record match verified",flush=True)
    return None
if __name__=="__main__":
    try:run()
    except SourceError as e:
        print("QURAN_NOTICE_HOLD: "+str(e))
