"""Inspect only structural metadata of official exports; never log verse text."""
import io,json,re,sqlite3,tempfile,zipfile,csv,sys
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from quran_export_recovery import candidate_urls
from quran_source import translation_catalog,_translation_record
from verbatim_source import settings,official_export
from source_common import SourceError,sha
def inspect_metadata(raw,expected):
    result={"sha256":sha(raw),"size":len(raw),"format":"zip" if zipfile.is_zipfile(io.BytesIO(raw)) else "sqlite" if raw.startswith(b"SQLite format 3\x00") else "text","files":[]}
    def scan(name,blob):
        item={"name":Path(name).name,"size":len(blob)}
        result["files"].append(item)
        if blob.startswith(b"SQLite format 3\x00"):
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/"source.sqlite";p.write_bytes(blob)
                db=sqlite3.connect(p.as_uri()+"?mode=ro&immutable=1",uri=True)
                try:
                    db.execute("PRAGMA trusted_schema=OFF")
                    tables=[]
                    for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                        if not re.fullmatch("[A-Za-z0-9_]+",t):continue
                        cols=[r[1] for r in db.execute('PRAGMA table_info("'+t+'")')]
                        record={"table":t,"columns":cols}
                        if re.search("meta|info|copyright|license|version|about|transcript",t,re.I):
                            rows=db.execute('SELECT * FROM "'+t+'" LIMIT 40').fetchall()
                            record["metadata_shape"]=[{"lengths":[len(str(x)) if x is not None else 0 for x in row],"has_version":any("1.1.3" in str(x) for x in row),"has_source":any("quranenc.com" in str(x).lower() for x in row),"has_update_url":any("/check/" in str(x) for x in row)} for row in rows]
                        tables.append(record)
                    item["tables"]=tables
                finally:db.close()
        else:
            try:t=blob.decode("utf-8-sig")
            except UnicodeError:return
            item["version_occurrences"]=t.count("1.1.3")
            item["source_occurrences"]=t.lower().count("quranenc.com")
            item["update_occurrences"]=t.count("/check/")
            item["sample_text_occurrences"]=t.count(expected)
            if name.lower().endswith(".csv"):
                try:
                    rows=csv.reader(io.StringIO(t))
                    first=next(rows,[])
                    item["header"]=[x if re.fullmatch("[A-Za-z0-9_ -]{1,40}",x) else "[non-header]" for x in first[:15]]
                    item["first_row_lengths"]=[len(x) for x in first[:15]]
                except csv.Error:pass
            if name.lower().endswith(".xml"):
                try:
                    root=ET.fromstring(t)
                    item["root_tag"]=root.tag
                    item["root_attribute_keys"]=list(root.attrib)
                    item["top_level_tags"]=list(dict.fromkeys(n.tag for n in root))[:25]
                except ET.ParseError:pass
    if result["format"]=="zip":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(x.file_size for x in z.infolist())>80*1024*1024:raise SourceError("Expanded export too large")
            for i in z.infolist()[:40]:
                if not i.is_dir() and i.file_size<=20*1024*1024:scan(i.filename,z.read(i))
    else:scan("source.sqlite" if result["format"]=="sqlite" else "source.csv",raw)
    return result
def main():
    entry=settings()["sources"]["quranenc"]
    catalog,_=translation_catalog();r=catalog[entry["translation_key"]]
    text=_translation_record(entry["translation_key"],1,1)["translation"]
    print("QURAN_CATALOG_DOWNLOAD_KEYS "+json.dumps([k for k in r if k.endswith("_url")]))
    for url in candidate_urls(r)[:4]:
        try:print("EXPORT_STRUCTURE "+json.dumps(inspect_metadata(official_export(url,"quranenc.com"),text),ensure_ascii=True),flush=True)
        except (SourceError,ValueError,sqlite3.Error,zipfile.BadZipFile) as e:print("EXPORT_INSPECT_HOLD "+type(e).__name__,flush=True)
if __name__=="__main__":main()
