"""Discover a recited full verse from its printed citation in the pinned official export."""
import io
import re
import zipfile
from functools import lru_cache
from xml.etree import ElementTree as ET

from hadith_source import sahih_gate
from quran_source import parse_tanzil
from source_common import http
from verbatim_source import HURL, guard, official_export
from phase29_direct_approval import need, normalize
from phase9_daily import sha

BASIS = "EXPLICIT_RECITATION_AND_PRINTED_FULL_VERSE_REFERENCE_V1"
TOPIC = "ibadat-04"
TEXT_URL = "https://tanzil.net/pub/download/index.php?quranType=simple&outType=txt-2&agree=true"
TEXT_HASH = "f3268cfe7a400add8a8024fe23368d66f58cc8baa51773fe94e323625c66344b"
META_URL = "https://tanzil.net/res/text/metadata/quran-data.xml"
META_HASH = "8867c1d88191472adec9db694b3cd9f135b1a2ef580574d32cf888dcb22c5c7a"
CITATION = re.compile(
    r"(?<!\w)(?:قرأ|فقرأ|تلا|فتلا|يقرأ|يتلو)(?:\s+هذه\s+الآية)?\s*[:：]?\s*«?\s*"
    r"(?:\{([^{}]+)\}|﴿([^﴿﴾]+)﴾)\s*\[([^\[\]:]+):\s*([0-9٠-٩]{1,3})\]"
)


@lru_cache(maxsize=1)
def references():
    raw = http(TEXT_URL, headers={"Accept": "text/plain"})
    metadata = http(META_URL, headers={"Accept": "application/xml"})
    need(sha(raw) == TEXT_HASH and sha(metadata) == META_HASH, "REFERENCE_EDITION_CHANGED")
    verses = parse_tanzil(raw)
    chapters = {item.get("name"): int(item.get("index"))
                for item in ET.fromstring(metadata).findall(".//suras/sura")}
    need(len(chapters) == 114, "CHAPTER_METADATA")
    return chapters, verses


def cited_ayah(narration, chapters, verses):
    matches = list(CITATION.finditer(normalize(narration)))
    if len(matches) != 1:
        return None
    match = matches[0]
    chapter = chapters.get(match[3])
    number = int(match[4])
    quoted = (match[1] or match[2]).strip()
    if len(quoted.split()) < 5 or len(quoted) < 25 or normalize(verses.get((chapter,number),"")) != quoted:
        return None
    return f"{chapter}:{number}"


def export_records(raw):
    need(sha(raw) == guard("hadeethenc")["export_sha256"], "HADITH_EDITION_CHANGED")
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw)) as book:
        shared = ["".join(item.itertext()) for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        rows = ET.fromstring(book.read("xl/worksheets/sheet1.xml")).findall(".//s:row", ns)
    def values(row):
        result = {}
        for cell in row:
            value = cell.find("s:v", ns)
            if value is not None:
                column = re.sub(r"[0-9]+$", "", cell.get("r"))
                result[column] = shared[int(value.text)] if cell.get("t") == "s" else value.text
        return result
    header = values(rows[1])
    need(all(header.get(k) == v for k,v in {"A":"id","D":"hadith_text_ar","E":"hadith_text","J":"grade_ar"}.items()), "EXPORT_COLUMNS")
    for row in rows[2:]:
        record = values(row)
        if record.get("J") == "صحيح" and re.fullmatch(r"[1-9][0-9]{0,8}",record.get("A","")):
            yield record["A"], record["D"], record["E"]


def leads(excluded_ayahs, excluded_hadiths):
    chapters, verses = references()
    export = official_export(HURL, "hadeethenc.com")
    candidates = []
    for hid, narration, urdu in export_records(export):
        if hid in excluded_hadiths:
            continue
        ayah = cited_ayah(narration, chapters, verses)
        if ayah and ayah not in excluded_ayahs:
            candidate = {"topic_id":TOPIC, "ayah_id":ayah, "hadith_provider_id":hid, "discovery_method":BASIS}
            candidates.append((len(urdu),candidate))
    # Prefer records that fit the existing source slide. Rendering still checks the complete text.
    return [c for _,c in sorted(candidates,key=lambda item:(item[0],item[1]["hadith_provider_id"]))]


def verify_recitation(candidate, raw):
    sahih_gate(raw)
    need(candidate["topic_id"] == TOPIC and raw["id"] == candidate["hadith_provider_id"]
         and cited_ayah(raw["arabic"], *references()) == candidate["ayah_id"], "RECITATION_REFERENCE_MISMATCH")
    return {"explicit_recitation":True, "printed_reference_matches":True}


def collect(query, stock, limit):
    from phase27_database import key, put
    from phase27_provider_evidence import record_label, single_label
    from phase27_scholar_batch import page_refs
    from phase27_verification import verify
    from phase29_direct_approval import eligible
    from source_common import SourceError
    from phase3_cloudflare import SmokeError

    candidates = leads(stock["blocked_ayahs"], stock["blocked_hadiths"])
    counts = {"matched":len(candidates), "stored":0, "held":0}
    for candidate in candidates[:20]:
        if counts["stored"] >= limit:
            break
        if not eligible(candidate):
            continue
        hid = candidate["hadith_provider_id"]
        if query("SELECT canonical_id FROM hadith_alias_registry WHERE source_record_id=?", [hid]):
            counts["held"] += 1
            continue
        url = "https://hadeethenc.com/en/browse/hadith/" + hid
        refs = page_refs(http(url, headers={"Accept":"text/html"}, attempts=2))
        if len(refs) != 1:
            counts["held"] += 1
            continue
        if query("SELECT canonical_id FROM hadith_alias_registry WHERE canonical_id=? OR source_record_id=?", [next(iter(refs)),hid]):
            counts["held"] += 1
            continue
        try:
            evidence = verify(candidate,query)
        except (SourceError, SmokeError):
            counts["held"] += 1
            continue
        label = single_label(refs,evidence)
        if not label:
            counts["held"] += 1
            continue
        status = "HOLD_QUALIFIED_RELIGIOUS_REVIEW" if evidence["canonical_id"] else "HOLD_CANONICAL_REFERENCE"
        if put(query,candidate,evidence,status):
            row = {"detail":{"candidate":candidate,"evidence":evidence,"publishable":False,"independent_review":False}}
            record_label(query,key(candidate),row,evidence,url,label)
            counts["stored"] += 1
    return counts
