import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in ("scripts", "topics", "editorial", "research", "visual"):
    sys.path.insert(0, str(ROOT / folder))

import phase18_daily_screen as p18
import phase28_memory as p28m
from phase9_daily import canonical, sha


class AutonomousThresholdTests(unittest.TestCase):
    def test_daily_thresholds_reads_autonomous_override_and_preserves_legacy_default(self):
        self.assertEqual(p28m.daily_thresholds(), (0.76, 0.82))
        self.assertEqual(
            p28m.daily_thresholds({"review_threshold": 0.658876, "hard_reject": 0.82}),
            (0.658876, 0.82),
        )

    def test_phase18_reuses_screen_hold_vector_and_passes_below_076(self):
        writer = {
            "status": "DRAFT",
            "title": "Narm Guftagu",
            "introduction": "Seedhi baat dil jeet leti hai.",
            "understanding": "Narm rawayya akhlaq ki pehchan hai.",
            "actions": ["Baat narmi se karein.", "Gusse par qabu rakhein.", "Har kisi ka ehtram karein."],
            "caption": "Narm guftagu akhlaq ki buniyad hai.",
            "alt_text": ["Slide 1", "Slide 2", "Slide 3", "Slide 4", "Slide 5"],
            "cta": "Apne ghar se aaghaz karein.",
            "hashtags": [],
        }
        hist_writer = {
            "status": "DRAFT",
            "title": "Namaz",
            "introduction": "Waqti pabandi zaroori hai.",
            "understanding": "Namaz ruhani sakoon deti hai.",
            "actions": ["Masjid jaein.", "Wuzu karein.", "Waqt par parhein."],
            "caption": "Namaz qaim rakhein.",
            "alt_text": ["Slide 1", "Slide 2", "Slide 3", "Slide 4", "Slide 5"],
            "cta": "Qaim rakhein.",
            "hashtags": [],
        }
        draft = {
            "date": "2026-12-09",
            "topic_id": "akhlaq-06",
            "writer": writer,
            "source_metadata": {
                "ayah_id": "2:83",
                "hadith_provider_id": "4560",
                "canonical_candidate": "sahih-bukhari:6953",
            },
        }
        digest = sha(canonical(draft).encode())
        notes = json.loads((ROOT / "config/phase15_review.json").read_text(encoding="utf-8"))["visual_summaries"].get(
            "akhlaq-06",
            {"quran": "Asal ayat ka matn aur tarjuma parhein.", "hadith": "Asal hadith aur uska hawala parhein."},
        )
        prose = p18.full_prose(draft["writer"], notes)
        ph = sha(prose.encode())

        cand_vec = [0.737] + [0.0] * 1023
        cand_vec = [x / sum(v * v for v in cand_vec) ** 0.5 for x in cand_vec]
        hist_vec = [1.0] + [0.0] * 1023
        # Make exact cosine ~0.737743 between cand_vec and hist_vec
        import math
        c = 0.737743
        s = math.sqrt(1.0 - c * c)
        cand_vec = [c, s] + [0.0] * 1022

        inserted = []
        cfg = json.loads((ROOT / "config/topic_engine_config.json").read_text())["similarity"]["supervised_policy"]

        def fake_query(sql, params=None):
            params = params or []
            if "stage='PHASE18_SEMANTIC_CALIBRATION'" in sql:
                return [{"detail": canonical({
                    "supervised_benchmark": "PASS",
                    "benchmark_sha256": cfg["benchmark_sha256"],
                    "model": p18.MODELS["embedding"],
                    "review_threshold": cfg["review_threshold"],
                    "hard_threshold": cfg["hard_reject"],
                    "duplicate_misses": 0,
                    "distinct_hard_rejects": 0,
                    "production_autonomous_calibrated": False,
                })}]
            if "stage='PHASE15_CRITIC'" in sql:
                return [{"detail": canonical({"draft_sha256": digest})}]
            if "stage='PHASE15_RENDER'" in sql:
                return [{"detail": canonical({"draft_sha256": digest})}]
            if "SELECT outcome FROM execution_logs WHERE run_id=? AND stage=?" in sql:
                return []
            if "SELECT COUNT(*) AS n FROM posts p" in sql:
                return [{"n": 1}]
            if "FROM posts p JOIN topics t" in sql:
                return [{"post_id": "FIRST-2026-12-05-IBADAT-06", "topic_id": "ibadat-06", "category": "Ibadat", "concept_id": "sincerity", "publish_date": "2026-12-05", "state": "PUBLISHED"}]
            if "INSERT INTO execution_logs" in sql and "STARTED" in sql:
                return [{"run_id": params[0]}]
            if "stage='PHASE16_SEMANTIC'" in sql:
                return []
            if "outcome='SCREEN_HOLD'" in sql:
                return [{
                    "detail": canonical({
                        "date": "2026-12-09",
                        "draft_sha256": digest,
                        "semantic_text_sha256": ph,
                        "model": p18.MODELS["embedding"],
                        "embedding": cand_vec,
                    })
                }]
            if "FROM post_topic_metadata" in sql:
                return [{"post_id": "FIRST-2026-12-05-IBADAT-06", "embedding_model": p18.MODELS["embedding"], "embedding_json": json.dumps(hist_vec)}]
            if "FROM execution_logs WHERE stage='PHASE14_WRITER'" in sql:
                return [{"detail": canonical({"draft": {"writer": hist_writer}})}]
            if "FROM execution_logs WHERE stage='PHASE15_RENDER'" in sql:
                return []
            if "used_ayahs" in sql or "used_hadiths" in sql:
                return []
            if "INSERT INTO execution_logs(run_id,stage,outcome,detail)" in sql:
                inserted.append((params[0], params[2], json.loads(params[3])))
                return []
            return []

        def fail_budget(*args, **kwargs):
            raise AssertionError("MUST_REUSE_PRIOR_EMBEDDING")

        import daily_backup as db_mod
        import phase25_hybrid_diagnostic as p25
        with mock.patch.object(db_mod, "candidate_rows", return_value=[{"detail": canonical(draft)}]), mock.patch.object(
            db_mod, "review_key", return_value="PHASE15-2026-12-09"
        ), mock.patch.object(
            p25, "historical_prose", return_value="Namaz waqt par aur ikhlas se parhein."
        ):
            p18.run(fake_query, "2026-12-09", fail_budget)

        self.assertEqual(len(inserted), 1)
        run_id, outcome, report = inserted[0]
        self.assertEqual(outcome, "SCREEN_PASS", msg=repr(report))
        self.assertEqual(run_id, f"PHASE18-DAILY-2026-12-09-{digest[:16]}-r076")
        self.assertEqual(report["embedding_origin"], "EXISTING_VERIFIED_EMBEDDING")
        self.assertEqual(report["review_threshold"], 0.76)
        self.assertEqual(report["decision"], "PASS")


if __name__ == "__main__":
    unittest.main()
