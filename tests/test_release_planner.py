import json
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import phase15_review as review
import phase14_generation as generation
import daily_backup as backup


class Planner(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY,run_id,stage,outcome,detail,
                                        created_at DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE topics(topic_id,enabled);
        """)

    def query(self, sql, params=()):
        return [dict(r) for r in self.db.execute(sql, params)]

    def test_rotate_held_topic_but_respect_enabled_library(self):
        self.db.executescript("""
            INSERT INTO topics VALUES ('muamlaat-02',1),('iman-03',1),('akhlaq-06',0);
            INSERT INTO execution_logs(stage,outcome,detail) VALUES
            ('PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',
             '{"topic_id":"muamlaat-02","date":"2026-12-26"}');
        """)
        with patch("phase6_registry_plan.history",return_value=[]):
            choices = generation.rotate_topics(self.query,"2026-12-27",
                                               {"muamlaat-02","iman-03","akhlaq-06"})
            self.assertEqual(choices,{"iman-03"})

    def test_reuse_only_exact_prose_and_model(self):
        calls = []
        def budget(role,model,payload):
            calls.append(role)
            return {"data":[[1.0]*1024]}
        for model,text in [("m","one"),("m","one"),("m","two"),("other","two")]:
            backup.batch_vectors(self.query,budget,model,[text],"test")
        self.assertEqual(calls,["embedding"]*3)

    def test_reserve_binding_and_limits(self):
        drafts=json.loads((ROOT/"config/reserve_drafts.json").read_text())
        for aid,entry in drafts.items():
            topic=entry["topic_id"]
            seed={**entry,"approval_id":aid}
            writer=generation.dynamic_writer_for_seed(topic,seed)
            self.assertEqual(writer,entry["writer"])
            ref={**seed,"canonical_id":"muslim:1","collection_reference":"Sahih Muslim 1"}
            self.assertTrue(backup.caption_fits(writer,ref))
            self.assertFalse(backup.caption_fits({**writer,"caption":"Question?"},ref))
            self.assertIsNone(generation.dynamic_writer_for_seed(topic,{**seed,"ayah_id":"0:0"}))
            generation.proposal({k:entry[k] for k in ("ayah_id","hadith_provider_id","writer")},seed)
            notes=review.summaries({"topic_id":topic,"source_pair_origin":aid},seed)
            self.assertLessEqual(len(backup.full_prose(writer,notes).encode()),1024)
