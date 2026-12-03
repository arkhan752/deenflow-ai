"""Local SQLite schema smoke checks. All values are synthetic identifiers, not religious texts."""
import sqlite3
import unittest
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "db/migrations/0001_initial.sql"

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.db.execute("INSERT INTO topics(topic_id,title,category) VALUES ('T','Synthetic','test')")
        self.db.execute("INSERT INTO topics(topic_id,title,category) VALUES ('U','Synthetic 2','test')")
        self.db.execute("INSERT INTO source_registry(source_id,provider,edition,source_url,terms_url) VALUES ('S','TEST','fixture','https://example.invalid','https://example.invalid')")
        self.post("P","T","2026-12-03")
        self.db.execute("INSERT INTO reservations(publish_date,post_id) VALUES ('2026-12-03','P')")
    def tearDown(self):
        self.db.close()
    def post(self,p,t,d,key=None):
        self.db.execute("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key) VALUES (?,?,?,?)",(p,t,d,key or p))
    def test_tables(self):
        expected={"topics","used_ayahs","used_hadiths","posts","reservations","source_registry","verification_logs","execution_logs"}
        actual={r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(expected,actual)
    def test_ayah_unique(self):
        self.post("Q","U","2026-12-04")
        self.db.execute("INSERT INTO used_ayahs(ayah_id,post_id,source_id,text_sha256) VALUES ('TEST-A','P','S','fixture')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO used_ayahs(ayah_id,post_id,source_id,text_sha256) VALUES ('TEST-A','Q','S','fixture')")
    def test_hadith_unique(self):
        self.post("Q","U","2026-12-04")
        self.db.execute("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES ('TEST-H','P','S','ID','TEST','صحيح','fixture')")
        for canonical,source_ref in [("TEST-H","ID2"),("TEST-H2","ID")]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES (?,'Q','S',?,'TEST','صحيح','fixture')",(canonical,source_ref))
    def test_date_lock(self):
        self.post("Q","U","2026-12-03")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO reservations(publish_date,post_id) VALUES ('2026-12-03','Q')")
    def test_cooldown(self):
        self.post("Q","T","2026-12-09")
        with self.assertRaisesRegex(sqlite3.IntegrityError,"topic cooldown"):
            self.db.execute("INSERT INTO reservations(publish_date,post_id) VALUES ('2026-12-09','Q')")
        self.post("R","T","2026-12-10")
        self.db.execute("INSERT INTO reservations(publish_date,post_id) VALUES ('2026-12-10','R')")
    def test_idempotency(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.post("Q","U","2026-12-05","P")
    def test_no_published_without_media(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE posts SET state='PUBLISHED' WHERE post_id='P'")
    def test_no_approval_without_evidence(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE source_registry SET rights_status='APPROVED' WHERE source_id='S'")
    def test_invalid_date_and_foreign_key(self):
        for t,d in [("T","2026-02-30"),("missing","2026-12-05")]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.post("Q",t,d)
    def test_post_identity(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE posts SET publish_date='2026-12-05' WHERE post_id='P'")

if __name__ == "__main__":
    unittest.main(verbosity=2)
