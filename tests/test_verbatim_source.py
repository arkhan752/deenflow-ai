"""Synthetic exact-copy tests; no religious source text."""
import sys,unittest,csv,io,urllib.error
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"research"))
import verbatim_source as v
from quran_export_recovery import inspect_csv_notice
class VerbatimTests(unittest.TestCase):
    def test_original_codepoints(self):
        s="\u067e\u064e\u0686\u060c  \u06cc\n"
        self.assertEqual(v.original(s),s)
        self.assertTrue(v.compare(s,s))
        for changed in (s.strip(),s.replace("  "," "),s.replace("\u064e",""),s+" "):
            with self.assertRaises(v.SourceError):v.compare(s,changed)
    def test_empty_invalid(self):
        for s in ("",None,"latin"):
            with self.assertRaises(v.SourceError):v.original(s)
    def test_mode_and_no_monetization(self):
        self.assertEqual(v.guard("quranenc")["translation_key"],"urdu_junagarhi")
        self.assertEqual(v.guard("hadeethenc")["terms_status"],"CONDITIONAL_VERBATIM_REPUBLICATION")
    def test_version_drift(self):
        with patch.object(v.q,"translation_catalog",return_value=({"urdu_junagarhi":{"version":"changed","last_update":"changed"}},"hash")):
            with self.assertRaises(v.SourceError):v.quran(1,1)
    def test_non_sahih_rejected(self):
        with patch.object(v.h,"fetch_pair",return_value={"grade":"\u062d\u0633\u0646"}):
            with self.assertRaises(v.SourceError):v.hadith("2962")
    def test_export_invalid(self):
        with self.assertRaises(v.SourceError):v.inspect_hadith_export(b"not an export")
    def test_official_export_retries_transient_network_and_503(self):
        good=MagicMock()
        good.read.return_value=b"ok-export"
        resp=MagicMock()
        resp.__enter__.return_value=good
        resp.__exit__.return_value=False
        opener=MagicMock()
        opener.open.side_effect=[
            urllib.error.URLError("temporary reset"),
            urllib.error.HTTPError("https://hadeethenc.com/browse/download/ur",503,"Service Unavailable",{},None),
            resp,
        ]
        with patch.object(v.urllib.request,"build_opener",return_value=opener),patch.object(v.time,"sleep") as slp:
            raw=v.official_export("https://hadeethenc.com/browse/download/ur","hadeethenc.com")
        self.assertEqual(raw,b"ok-export")
        self.assertEqual(opener.open.call_count,3)
        self.assertEqual([c.args[0] for c in slp.call_args_list],[1,2])
    def test_official_export_does_not_retry_404_or_bad_host(self):
        opener=MagicMock()
        opener.open.side_effect=urllib.error.HTTPError("https://hadeethenc.com/browse/download/ur",404,"Not Found",{},None)
        with patch.object(v.urllib.request,"build_opener",return_value=opener),patch.object(v.time,"sleep") as slp:
            with self.assertRaises(v.SourceError):v.official_export("https://hadeethenc.com/browse/download/ur","hadeethenc.com")
        self.assertEqual(opener.open.call_count,1)
        slp.assert_not_called()
        with self.assertRaises(v.SourceError):v.official_export("https://evil.example/export","hadeethenc.com")
class QuranNoticeTests(unittest.TestCase):
    def export(self,notice=None,translation="fixture",footnotes="fixture note",duplicate=False):
        n=notice if notice is not None else "Fictional provider notice for test only.\nVersion 1.1.3. https://quranenc.com/en/check/urdu_junagarhi/v1.1.3-csv.1\nPreserve the source metadata."
        buf=io.StringIO(newline="")
        w=csv.writer(buf)
        w.writerow([n,"","","",""])
        w.writerow(["id","sura","aya","translation","footnotes"])
        w.writerow(["1","1","1",translation,footnotes])
        if duplicate:w.writerow(["2","1","1",translation,footnotes])
        return buf.getvalue().encode(),n
    def test_multiline_notice_exact(self):
        raw,n=self.export()
        out=inspect_csv_notice(raw,"1.1.3",{"translation":"fixture","footnotes":"fixture note"})
        self.assertEqual(out["source_notice"],n)
        self.assertEqual(out["notice_sha256"],v.sha(n.encode()))
        self.assertTrue(out["record_exact_match"] and out["footnotes_exact_match"])
    def test_notice_or_record_mismatch_holds(self):
        for raw,_ in (self.export(notice="unverified"),self.export(translation="changed"),self.export(footnotes="changed"),self.export(duplicate=True)):
            with self.assertRaises(v.SourceError):inspect_csv_notice(raw,"1.1.3",{"translation":"fixture","footnotes":"fixture note"})

if __name__=="__main__":unittest.main(verbosity=2)
