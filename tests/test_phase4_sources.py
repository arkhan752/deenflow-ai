"""Offline Phase 4 tests; synthetic fixtures are not scripture."""
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch,MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"research"))
import source_common as common
import quran_source as q
import hadith_source as h

def fixture():
    return ("# Tanzil Project Version 1.1\n# Copyright test fixture\n# Creative Commons Attribution 3.0\n# https://tanzil.net\n"+"\n".join(f"{s}|{a}|اختبار" for s,n in enumerate(q.COUNTS,1) for a in range(1,n+1))+"\n").encode()
class QuranTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(q.COUNTS),114)
        self.assertEqual(sum(q.COUNTS),6236)
    def test_exact_text(self):
        raw=fixture()
        rows=q.parse_tanzil(raw)
        self.assertEqual(len(rows),6236)
        self.assertEqual(rows[1,1],"اختبار")
        self.assertEqual(common.sha(rows[1,1].encode()),common.sha("اختبار".encode()))
    def test_preserve_spaces_and_marks(self):
        raw=fixture().replace("1|1|اختبار".encode(),"1|1| اختبارٌ ".encode(),1)
        self.assertEqual(q.parse_tanzil(raw)[1,1]," اختبارٌ ")
    def test_duplicate_missing_invalid_version(self):
        raw=fixture()
        for bad in (raw.replace(b"1|2|",b"1|1|",1),raw.replace(b"Version 1.1",b"Version 9.9",1),raw[:500]):
            with self.assertRaises(common.SourceError): q.parse_tanzil(bad)
    def test_key_limits(self):
        for s,a in [(0,1),(1,8),(115,1),(True,1)]:
            with self.assertRaises(common.SourceError): q.key(s,a)
    def test_rights_blocks_before_network(self):
        with patch.object(q,"translation_catalog") as catalog:
            with self.assertRaises(common.RightsBlocked): q.translation(1,1)
            catalog.assert_not_called()
    def test_current_catalog_envelope(self):
        row={"key":"fixture","language_iso_code":"ur","version":"1","last_update":123,"title":"fixture","description":"fixture"}
        for value in ({"translations":[row]},[row]):
            with patch.object(q,"read_json",return_value=(value,"hash")):
                result,_=q.translation_catalog()
                self.assertEqual(result["fixture"],row)
    def test_catalog_html_recovers_but_does_not_accept_wrong_language(self):
        row={"key":"fixture","language_iso_code":"ur","version":"1","last_update":123,"title":"fixture","description":"fixture"}
        bad=common.SourceError("Invalid source JSON")
        with patch.object(q,"read_json",side_effect=[bad,({"translations":[row]},"hash")]) as read:
            self.assertEqual(q.translation_catalog()[0]["fixture"],row)
            self.assertEqual(read.call_args.args[0],"https://quranenc.com/api/v1/translations/list/ur?language=ur")
        with patch.object(q,"read_json",side_effect=[bad,([dict(row,language_iso_code="en")],"hash")]):
            with self.assertRaises(common.SourceError):q.translation_catalog()
    def test_translation_id_mismatch(self):
        with patch.object(q,"read_json",return_value=({"sura":"1","aya":"2","translation":"fixture"},"hash")):
            with self.assertRaises(common.SourceError): q._translation_record("fixture",1,1)
class HadithTests(unittest.TestCase):
    def pair(self,grade="صحيح",uid="42",reference="fixture reference"):
        return h.validate_pair("42",{"id":"42","hadeeth":"fixture","grade":grade,"reference":reference,"attribution":"fixture"},{"id":uid,"hadeeth":"fixture"},"a","b")
    def test_exact_grade(self):
        self.assertTrue(h.sahih_gate(self.pair()))
    def test_reject_nonexact(self):
        for grade in ("صحيح.","حسن","حسن صحيح","ضعيف","Sahih"," صحيح"):
            with self.assertRaises(common.SourceError): h.sahih_gate(self.pair(grade))
    def test_missing_grade_reference_or_id(self):
        for kwargs in ({"grade":""},{"uid":"43"},{"reference":""}):
            with self.assertRaises(common.SourceError): self.pair(**kwargs)
    def test_conflicting_locale_grade(self):
        r=self.pair();r["urdu_grade"]="ضعيف"
        with self.assertRaises(common.SourceError): h.sahih_gate(r)
    def test_hadith_rights_block(self):
        with patch.object(h,"fetch_pair") as p:
            with self.assertRaises(common.RightsBlocked):h.approved_hadith("42")
            p.assert_not_called()
class HTTPTests(unittest.TestCase):
    def test_publisher_fallback_only_accepts_pinned_hosts_and_exact_success(self):
        with patch.object(common.subprocess,"run") as run:
            for url in ("https://quranenc.com.example.org", "http://quranenc.com", "https://user@hadeethenc.com"):
                with self.assertRaises(common.SourceError):common.publisher_read(url,32)
            run.assert_not_called()
            run.return_value.returncode=0
            for data in (b"html302",b"200",b"too long200"):
                run.return_value.stdout=data
                with self.assertRaises(common.SourceError):common.publisher_read("https://quranenc.com/",4)
            run.return_value.stdout=b"ok200"
            self.assertEqual(common.publisher_read("https://quranenc.com/",4),b"ok")
    def test_invalid_json(self):
        with patch.object(common,"http",return_value=b"<html>fixture</html>"):
            with self.assertRaises(common.SourceError):common.read_json("https://example.invalid")
    def test_http_404_not_retried(self):
        mock=MagicMock()
        mock.open.side_effect=urllib.error.HTTPError("https://example.invalid",404,"fixture",{},None)
        with patch.object(common.urllib.request,"build_opener",return_value=mock),patch.object(common.time,"sleep") as wait:
            with self.assertRaisesRegex(common.SourceError,"404"):common.http("https://example.invalid")
            self.assertEqual(mock.open.call_count,1);wait.assert_not_called()
    def test_retry_429_bounded(self):
        mock=MagicMock()
        mock.open.side_effect=urllib.error.HTTPError("https://example.invalid",429,"fixture",{"Retry-After":"1"},None)
        with patch.object(common.urllib.request,"build_opener",return_value=mock),patch.object(common.time,"sleep"):
            with self.assertRaises(common.SourceError):common.http("https://example.invalid")
            self.assertEqual(mock.open.call_count,3)
    def test_reject_non_https(self):
        with self.assertRaises(common.SourceError):common.http("http://example.invalid")
if __name__=="__main__":unittest.main(verbosity=2)
