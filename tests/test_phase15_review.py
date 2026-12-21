import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import phase15_review as p
class Review(unittest.TestCase):
    def test_large_slide_reencoded_with_size_limit(self):
        from unittest.mock import Mock
        im=Mock()
        def encode(out,**kw):
            out.write(b"x"*(512001 if kw["quality"]==90 else 500000))
        im.save.side_effect=encode
        self.assertEqual(len(p.encode_slide(im)),500000)
        self.assertEqual(im.save.call_count,2)
        im.save.side_effect=lambda out,**kw:out.write(b"x"*512001)
        with self.assertRaisesRegex(p.SmokeError,"IMAGE_SIZE"):p.encode_slide(im)

    def test_critic_requires_all_checks(self):
        obj={"decision":"PASS","checks":dict.fromkeys(p.CHECKS,True),"issues":[]}
        self.assertTrue(p.parse_critic({"response":obj})[1])
        obj["checks"][p.CHECKS[0]]=False
        self.assertFalse(p.parse_critic({"response":obj})[1])
        obj["checks"][p.CHECKS[0]]="true"
        with self.assertRaises(Exception):p.parse_critic({"response":obj})
    def test_backup_batches_are_disjoint_bounded_and_stable(self):
        from daily_backup import candidate_batches
        self.assertEqual(candidate_batches([]),[])
        self.assertEqual(candidate_batches(list(range(5))),[list(range(5))])
        self.assertEqual(candidate_batches(list(range(25))),[list(range(8)),list(range(8,16))])
    def test_layout_backup_only_for_exact_overflow(self):
        from daily_backup import layout_overflow
        for reason in ("Text overflow at minimum font size: title","Text overflow at minimum font size: footnotes",
                       "Text overflow at minimum font size: reference",
                       "Text overflow at minimum font size: arabic",
                       "Text overflow at minimum font size: urdu",
                       "Premium evidence overflow; do not truncate"):
            self.assertTrue(layout_overflow(reason))
        for reason in (None, "VisualError", "SOURCE_CHANGED", "Font missing glyphs: U+1234",
                       "Text overflow at minimum font size: unknown"):
            self.assertFalse(layout_overflow(reason))
    def test_long_understanding_keeps_all_text_and_minimum_font(self):
        from daily_backup import layout_overflow
        self.assertTrue(layout_overflow("Text overflow at minimum font size: understanding"))
        text=("Rozana apne waqt ka khayal rakhein. "*12).strip()
        bg=p.Image.new("RGB",(1080,1350))
        _,blocks=p.premium.ordinary(bg,{"position":4,"text":text},{"quran":"Pehla","hadith":"Doosra"})
        block=blocks[-1]
        self.assertEqual(block["text"],text)
        self.assertEqual(block["lines"][-1]["end"],len(text))
        self.assertGreaterEqual(block["font_size"],30)
        self.assertLessEqual(block["lines"][-1]["ink_box"][3],1148)

    def test_reader_copy_rejects_bad_definition_and_prompt_leak(self):
        from phase14_generation import check_reader_copy
        w=p.ce.fixture_writer()
        check_reader_copy(w)
        for text in ("Razamandi, yaani faiz", "Is brief ke mutabiq"):
            with self.assertRaises(p.ce.EditorialError):
                check_reader_copy(dict(w,understanding=text))

    def test_policy(self):
        from phase9_budget import LIMITS
        c=p.settings()
        self.assertGreaterEqual(LIMITS["embedding"],6)
        self.assertFalse(c["automatic_regeneration"]);self.assertEqual(c["max_image_attempts_per_date"],1)
        self.assertFalse(c["publishable"]);self.assertFalse(c["source_text_to_ai"])
    def test_critic_failure_triggers_alternate(self):
        import json
        import daily_backup
        digest="a"*64;original={"topic_id":"iman-04"};date="2026-12-12"
        def fake(outcome,bound_digest):
            def query(sql,params=None):
                if "PHASE18_DAILY_SEMANTIC" in sql:return []
                if "PHASE15_RENDER" in sql:return []
                if "PHASE15_CRITIC" in sql:
                    return [] if outcome is None else [{"outcome":outcome,"detail":json.dumps({"draft_sha256":bound_digest})}]
                self.fail("Unexpected query: "+sql)
            return query
        self.assertFalse(daily_backup.needs_alternate(fake(None,digest),date,original,digest))
        self.assertTrue(daily_backup.needs_alternate(fake("HOLD",digest),date,original,digest))
        self.assertTrue(daily_backup.needs_alternate(fake("REJECT",digest),date,original,digest))
        self.assertFalse(daily_backup.needs_alternate(fake("PROSE_PASS",digest),date,original,digest))
        self.assertFalse(daily_backup.needs_alternate(fake("HOLD","b"*64),date,original,digest))
    def test_safe_surfaces_editorial_and_critic_lock_reasons(self):
        self.assertEqual(p.safe(p.ce.EditorialError("Invalid model JSON")),"Invalid model JSON")
        self.assertEqual(p.safe(p.ce.EditorialError("Invalid original Roman Urdu field: title")),"Invalid original Roman Urdu field: title")
        self.assertEqual(p.safe(p.SmokeError("CRITIC_ALREADY_ATTEMPTED_OR_REJECTED")),"CRITIC_ALREADY_ATTEMPTED_OR_REJECTED")
        self.assertEqual(p.safe(p.SmokeError("NO_DISTINCT_BACKUP")),"NO_DISTINCT_BACKUP")
    def test_locked_critic_does_not_infer(self):
        d={"topic_id":"huqooq-04","writer":p.ce.fixture_writer()}
        def query(sql,params=None):
            return [{"outcome":"REJECT","detail":"{}"}]
        with self.assertRaisesRegex(p.SmokeError,"CRITIC_ALREADY_ATTEMPTED"):
            p.review_critic(query,"key",d,"hash",None,{},lambda *a:self.fail("unexpected inference"))
    def test_general_rights_require_general_source_ids(self):
        self.assertNotIn("first-release"," ".join(p.settings()["source_ids"]))
        result=p.rights(lambda *a:[{"rights_status":"PENDING","social_media_allowed":0,"evidence_id":None,"source_version":"v1"}])
        self.assertEqual(set(result.values()),{"PENDING"})
    def test_dynamic_backup_writers_valid_and_pool3_recovers(self):
        import json,sqlite3
        from pathlib import Path
        import caption_format, phase16_semantic, phase27_approved, phase27_review_intake, daily_backup
        cfg=json.loads((Path(__file__).resolve().parents[1]/"config/dynamic_backup_writers.json").read_text(encoding="utf-8"))
        writers=cfg["writers"]
        self.assertGreaterEqual(len(writers),6)
        for aid,item in writers.items():
            w=p.ce.validate_writer(item["writer"])
            cap=caption_format.format_reader_caption(w,{"id":item["ayah_id"]},{"reference":"Sahih Muslim 1"})
            self.assertLessEqual(len(cap),650)
            prose=phase16_semantic.full_prose(w,{"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."})
            self.assertLessEqual(len(prose.encode()),1024)
        # Isolated SQLite test: batch1+batch2 fail threshold, pool3 dynamic pair succeeds.
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);CREATE TABLE topics(topic_id TEXT,enabled INTEGER);CREATE TABLE posts(post_id TEXT,publish_date TEXT,topic_id TEXT,state TEXT,instagram_media_id TEXT,published_at TEXT);CREATE TABLE used_ayahs(ayah_id TEXT);CREATE TABLE used_hadiths(source_record_id TEXT,canonical_id TEXT);CREATE TABLE hadith_alias_registry(source_id TEXT,source_record_id TEXT,canonical_id TEXT,collection_reference TEXT,evidence_id TEXT,reviewed_at TEXT,status TEXT,PRIMARY KEY(source_id,source_record_id));CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER);CREATE TABLE editorial_relationships(relationship_id TEXT,status TEXT,topic_id TEXT);CREATE TABLE topic_concepts(topic_id TEXT,concept_id TEXT);")
        for s in ("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"):db.execute("INSERT INTO source_registry VALUES(?,'APPROVED',1,0,0)",[s])
        for r in json.loads((Path(__file__).resolve().parents[1]/"data/topics/seed_topics.json").read_text())["topics"]:db.execute("INSERT INTO topics VALUES(?,1)",[r["topic_id"]])
        q=lambda sql,params=None:[dict(x) for x in db.execute(sql,params or [])]
        aid="SOURCE27-6c1e484fde156bad60e7583ca29412d3"
        c={"topic_id":"akhlaq-07","ayah_id":"113:5","hadith_provider_id":"4706"}
        ev={"canonical_id":"muslim:2564","canonical_evidence_status":"EXPLICIT_SINGLE_REFERENCE","source_metadata":{"ayah_id":"113:5","hadith_provider_id":"4706","grade":"SAHIH_SOURCE_METADATA","canonical_candidate":"muslim:2564"}}
        rev={"candidate_run_id":aid,"verification_sha256":phase27_approved.digest(ev),"decision":"APPROVED","reviewer_id":"fixture-only","reviewed_at":"2026-01-01T00:00:00Z","canonical_id":"muslim:2564","relationship_kind":"THEMATIC","reviewed_brief":"Hasad aur dushmani se bachna.","evidence_links":["https://quran.com/113/5","https://hadeethenc.com/ar/browse/hadith/4706"]}
        q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE27_SOURCE_CANDIDATE','HOLD_QUALIFIED_RELIGIOUS_REVIEW',?)",[aid,phase27_approved.canonical({"candidate":c,"evidence":ev,"publishable":False})])
        phase27_review_intake.admit(q,rev,lambda *a:ev)
        pool3=daily_backup.dynamic_backup_pool(q,"2026-12-09",{"topic_id":"akhlaq-06"},[],{r["topic_id"] for r in q("SELECT topic_id FROM topics WHERE enabled=1")},json.loads((Path(__file__).resolve().parents[1]/"data/topics/seed_topics.json").read_text())["topics"],[],set())
        self.assertEqual(len(pool3),1)
        self.assertEqual(pool3[0][0],"akhlaq-07")
    def test_phase15_local_layout_v3_runs_before_daily_backup_prepare(self):
        import datetime as dt, json, sqlite3, tempfile
        from unittest.mock import patch
        import daily_backup
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("""
            CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);
            CREATE TABLE posts(post_id TEXT,publish_date TEXT,state TEXT);
            CREATE TABLE topics(topic_id TEXT,enabled INTEGER);
            CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER,evidence_id TEXT,source_version TEXT);
        """)
        for s in ("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"):
            db.execute("INSERT INTO source_registry VALUES(?,'APPROVED',1,0,0,'ev-1','1.0')",[s])
        date=p.target_date(dt.datetime.now(dt.timezone.utc))
        writer={"status":"DRAFT","title":"Takabbur se bachein, narmi apnaein","introduction":"Takabbur dil ko sakht karta hai aur narmi izzat barhati hai.","understanding":"Quran aur Sahih Hadith narmi aur aazizi ikhtiyar karne ki taleem dete hain.","actions":["Baat cheet mein aazizi rakhein","Doosron ki izzat karein","Ghusse mein narmi apnaein"],"caption":"Aazizi aur narmi behtareen akhlaq hain.","alt_text":["Taaruf","Quran hawala","Hadith hawala","Samajh","Amal"],"cta":"Rozana narmi ke saath baat karein.","hashtags":["#DeenFlowAI","#Akhlaq","#Aazizi"]}
        draft={"date":date,"topic_id":"akhlaq-06","writer":writer,"source_metadata":{"ayah_id":"31:18","hadith_provider_id":"5497"},"caption_preview":"cap","alias_status":"VERIFIED","publishable":False,"scope":"PRIVATE_REVIEW_ONLY","production_gates":"HOLD"}
        digest=p.sha(p.canonical(draft).encode())
        key=daily_backup.review_key(date,draft)
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",["PHASE14-"+date,p.canonical(draft)])
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'HOLD',?)",[key,p.RENDER,p.canonical({"draft_sha256":digest,"reason":"Text overflow at minimum font size: footnotes"})])
        db.commit()
        def fake_remote(_db,_tok,sql,params=None):
            cur=db.execute(sql,params or []);out=[dict(x) for x in cur.fetchall()];db.commit();return out
        prepare_calls=[]
        with tempfile.TemporaryDirectory() as tmp:
            def fake_encrypt(_folder,dest,_pw):
                dest.write_bytes(b"7z-test")
            dest_file=p.ROOT/"phase15-review-encrypted.7z"
            try:
                with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
                     patch.object(p,"secret",return_value="tok"), \
                     patch.object(p,"find_db",return_value="db-id"), \
                     patch.object(p,"remote",side_effect=fake_remote), \
                     patch.object(daily_backup,"prepare",side_effect=lambda *a,**kw:prepare_calls.append(a)), \
                     patch.object(p,"build",return_value={"fake":True}), \
                     patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
                     patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
                     patch.object(p,"review_critic",return_value={"decision":"PASS","checks":{},"issues":[]}), \
                     patch.object(p,"tanzil_notice",return_value=b"tz"), \
                     patch.object(p,"render_once",return_value=[{"position":1,"sha256":"a"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":[]},{"position":6,"sha256":"b"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":["source_notices"],"notice_sha256":"c"*64}]), \
                     patch.object(p,"encrypt",side_effect=fake_encrypt):
                    p.main()
            finally:
                dest_file.unlink(missing_ok=True)
                rows=[dict(x) for x in db.execute("SELECT stage,outcome FROM execution_logs WHERE run_id=? ORDER BY log_id",[key]).fetchall()]
                db.close()
        self.assertEqual(prepare_calls,[])
        self.assertIn({"stage":"PHASE15_LOCAL_LAYOUT_V3","outcome":"STARTED"},rows)
        self.assertEqual(rows[-1],{"stage":p.RENDER,"outcome":"ENCRYPTED_REVIEW_READY"})
    def test_parse_critic_extracts_unique_json_from_prose_and_rejects_ambiguous(self):
        obj={"decision":"PASS","checks":dict.fromkeys(p.CHECKS,True),"issues":[]}
        wrapped={"response":"Here is the review:\n```json\n"+p.canonical(obj)+"\n```\nDone."}
        parsed,passed=p.parse_critic(wrapped)
        self.assertTrue(passed)
        self.assertEqual(parsed,obj)
        ambiguous={"response":p.canonical(obj)+" "+p.canonical({**obj,"decision":"REJECT"})}
        with self.assertRaises(p.ce.EditorialError):
            p.parse_critic(ambiguous)
    def test_critic_hold_triggers_backup_with_unused_image_and_unrecovered_exits_hold(self):
        import datetime as dt, json, sqlite3, tempfile
        from unittest.mock import patch
        import daily_backup
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("""
            CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);
            CREATE TABLE posts(post_id TEXT,publish_date TEXT,state TEXT);
            CREATE TABLE topics(topic_id TEXT,enabled INTEGER);
            CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER,evidence_id TEXT,source_version TEXT);
        """)
        for s in ("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"):
            db.execute("INSERT INTO source_registry VALUES(?,'APPROVED',1,0,0,'ev-1','1.0')",[s])
        date=p.target_date(dt.datetime.now(dt.timezone.utc))
        writer={"status":"DRAFT","title":"Sachai apnaein","introduction":"Rozmarrah ki baat cheet mein sachai zaroori hai.","understanding":"Sachai imaan aur akhlaq ki buniyad hai.","actions":["Sach bolein","Jhoot se bachein","Amanat nibhaein"],"caption":"Sachai behtareen akhlaq hai.","alt_text":["Taaruf","Quran","Hadith","Samajh","Amal"],"cta":"Hamesha sach bolein.","hashtags":[]}
        orig={"date":date,"topic_id":"akhlaq-01","writer":writer,"source_metadata":{"ayah_id":"9:119","hadith_provider_id":"5504","canonical_candidate":"muslim:2607"},"caption_preview":"cap","alias_status":"VERIFIED","publishable":False,"scope":"PRIVATE_REVIEW_ONLY","production_gates":"HOLD"}
        orig_digest=p.sha(p.canonical(orig).encode())
        backup={**orig,"topic_id":"iman-07","source_metadata":{"ayah_id":"39:53","hadith_provider_id":"4318","canonical_candidate":"muslim:2759"},"replaces_sha256":orig_digest}
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",["PHASE14-"+date,p.canonical(orig)])
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'HOLD',?)",[daily_backup.review_key(date,orig),p.CRITIC,p.canonical({"draft_sha256":orig_digest,"reason":"Invalid model JSON"})])
        db.commit()
        def fake_remote(_db,_tok,sql,params=None):
            cur=db.execute(sql,params or []);out=[dict(x) for x in cur.fetchall()];db.commit();return out
        def fake_prepare(q,d,draft,dig,budget):
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'DAILY_BACKUP_DRAFT','DRAFT_REVIEW_REQUIRED',?)",["BACKUP-"+d,p.canonical(backup)])
            db.commit()
        bg_calls=[]
        with tempfile.TemporaryDirectory():
            dest_file=p.ROOT/"phase15-review-encrypted.7z"
            try:
                with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
                     patch.object(p,"secret",return_value="tok"), \
                     patch.object(p,"find_db",return_value="db-id"), \
                     patch.object(p,"remote",side_effect=fake_remote), \
                     patch.object(daily_backup,"prepare",side_effect=fake_prepare), \
                     patch.object(p,"build",return_value={"fake":True}), \
                     patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
                     patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
                     patch.object(p,"review_critic",return_value={"decision":"PASS","checks":{},"issues":[]}), \
                     patch.object(p.background,"generate",side_effect=lambda bgpath,**kw:(bgpath.mkdir(exist_ok=True),p.Image.new("RGB",(1080,1350),"#12382d").save(bgpath/"background.jpg"),bg_calls.append(kw))), \
                     patch.object(p,"tanzil_notice",return_value=b"tz"), \
                     patch.object(p,"render_once",return_value=[{"position":1,"sha256":"a"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":[]},{"position":6,"sha256":"b"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":["source_notices"],"notice_sha256":"c"*64}]), \
                     patch.object(p,"encrypt",side_effect=lambda f,d,pw:d.write_bytes(b"7z-test")):
                    p.main()
            finally:
                dest_file.unlink(missing_ok=True)
                alt_rows=[dict(x) for x in db.execute("SELECT stage,outcome FROM execution_logs WHERE run_id=? ORDER BY log_id",[daily_backup.review_key(date,backup)]).fetchall()]
        self.assertEqual(len(bg_calls),1)
        self.assertEqual(alt_rows[-1],{"stage":p.RENDER,"outcome":"ENCRYPTED_REVIEW_READY"})
        # Unrecovered backup critic failure logs HOLD and exits cleanly (non-fatal).
        with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
             patch.object(p,"secret",return_value="tok"), \
             patch.object(p,"find_db",return_value="db-id"), \
             patch.object(p,"remote",side_effect=fake_remote), \
             patch.object(p,"build",return_value={"fake":True}), \
             patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
             patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
             patch.object(p,"review_critic",side_effect=p.SmokeError("CRITIC_ALREADY_ATTEMPTED_OR_REJECTED")):
            self.assertIsNone(p.main())
        db.close()
    def test_daily_backup_prepare_reaches_candidate_selection_on_critic_hold(self):
        import json, sqlite3
        from pathlib import Path
        from unittest.mock import patch
        import daily_backup
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);CREATE TABLE topics(topic_id TEXT,enabled INTEGER);CREATE TABLE posts(post_id TEXT,publish_date TEXT,topic_id TEXT,state TEXT,instagram_media_id TEXT,published_at TEXT,manifest_sha256 TEXT);CREATE TABLE reservations(post_id TEXT,state TEXT,manifest_sha256 TEXT);CREATE TABLE used_ayahs(ayah_id TEXT,post_id TEXT);CREATE TABLE used_hadiths(source_record_id TEXT,canonical_id TEXT,post_id TEXT);CREATE TABLE hadith_alias_registry(source_id TEXT,source_record_id TEXT,canonical_id TEXT,collection_reference TEXT,evidence_id TEXT,reviewed_at TEXT,status TEXT,PRIMARY KEY(source_id,source_record_id));CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER);")
        for r in json.loads((Path(__file__).resolve().parents[1]/"data/topics/seed_topics.json").read_text())["topics"]:
            db.execute("INSERT INTO topics VALUES(?,1)",[r["topic_id"]])
        date="2026-12-11"
        orig={"date":date,"topic_id":"ibadat-04","writer":p.ce.fixture_writer(),"source_metadata":{"ayah_id":"11:102","hadith_provider_id":"5811"}}
        dig=p.sha(p.canonical(orig).encode())
        rkey=daily_backup.review_key(date,orig)
        q=lambda sql,params=None:[dict(x) for x in db.execute(sql,params or [])]
        # No HOLD recorded yet -> prepare does nothing.
        daily_backup.prepare(q,date,orig,dig,lambda *a:self.fail("must not prepare without HOLD"))
        # Critic HOLD passes needs_alternate and reaches candidate backup preparation.
        q("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'HOLD',?)",[rkey,p.CRITIC,p.canonical({"draft_sha256":dig,"reason":"Invalid model JSON"})])
        with patch.object(daily_backup,"eligible_topics",side_effect=RuntimeError("STOP_AFTER_CRITIC_GUARD")):
            with self.assertRaisesRegex(RuntimeError,"STOP_AFTER_CRITIC_GUARD"):
                daily_backup.prepare(q,date,orig,dig,lambda *a:{})
        db.close()
    def test_intra_run_overflow_self_heals_via_local_layout_then_backup(self):
        import datetime as dt, json, sqlite3, tempfile
        from unittest.mock import patch
        import daily_backup
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("""
            CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);
            CREATE TABLE posts(post_id TEXT,publish_date TEXT,state TEXT);
            CREATE TABLE topics(topic_id TEXT,enabled INTEGER);
            CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER,evidence_id TEXT,source_version TEXT);
        """)
        for s in ("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"):
            db.execute("INSERT INTO source_registry VALUES(?,'APPROVED',1,0,0,'ev-1','1.0')",[s])
        date=p.target_date(dt.datetime.now(dt.timezone.utc))
        writer={"status":"DRAFT","title":"Takabbur se bachein, narmi apnaein","introduction":"Takabbur dil ko sakht karta hai aur narmi izzat barhati hai.","understanding":"Quran aur Sahih Hadith narmi aur aazizi ikhtiyar karne ki taleem dete hain.","actions":["Baat cheet mein aazizi rakhein","Doosron ki izzat karein","Ghusse mein narmi apnaein"],"caption":"Aazizi aur narmi behtareen akhlaq hain.","alt_text":["Taaruf","Quran","Hadith","Samajh","Amal"],"cta":"Rozana narmi ke saath baat karein.","hashtags":["#DeenFlowAI","#Akhlaq","#Aazizi"]}
        orig={"date":date,"topic_id":"akhlaq-06","writer":writer,"source_metadata":{"ayah_id":"31:18","hadith_provider_id":"5497"},"caption_preview":"cap","alias_status":"VERIFIED","publishable":False,"scope":"PRIVATE_REVIEW_ONLY","production_gates":"HOLD"}
        orig_digest=p.sha(p.canonical(orig).encode())
        backup={**orig,"topic_id":"iman-07","source_metadata":{"ayah_id":"39:53","hadith_provider_id":"4318","canonical_candidate":"muslim:2759"},"replaces_sha256":orig_digest}
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",["PHASE14-"+date,p.canonical(orig)])
        db.commit()
        def fake_remote(_db,_tok,sql,params=None):
            cur=db.execute(sql,params or []);out=[dict(x) for x in cur.fetchall()];db.commit();return out
        def fake_prepare(q,d,draft,dig,budget):
            if not daily_backup.needs_alternate(q,d,draft,dig):
                return
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'DAILY_BACKUP_DRAFT','DRAFT_REVIEW_REQUIRED',?)",["BACKUP-"+d,p.canonical(backup)])
            db.commit()
        ok_slides=[{"position":1,"sha256":"a"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":[]},{"position":6,"sha256":"b"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":["source_notices"],"notice_sha256":"c"*64}]
        render_calls=[]
        def overflow_then_backup(q,h,d,notes,im,folder):
            render_calls.append(d["topic_id"])
            if d["topic_id"]=="akhlaq-06":
                raise p.background.VisualError("Text overflow at minimum font size: understanding")
            return ok_slides
        with tempfile.TemporaryDirectory():
            dest_file=p.ROOT/"phase15-review-encrypted.7z"
            try:
                with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
                     patch.object(p,"secret",return_value="tok"), \
                     patch.object(p,"find_db",return_value="db-id"), \
                     patch.object(p,"remote",side_effect=fake_remote), \
                     patch.object(daily_backup,"prepare",side_effect=fake_prepare), \
                     patch.object(p,"build",return_value={"fake":True}), \
                     patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
                     patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
                     patch.object(p,"review_critic",return_value={"decision":"PASS","checks":{},"issues":[]}), \
                     patch.object(p.background,"generate",side_effect=lambda bgpath,**kw:(bgpath.mkdir(exist_ok=True),p.Image.new("RGB",(1080,1350),"#12382d").save(bgpath/"background.jpg"))), \
                     patch.object(p,"tanzil_notice",return_value=b"tz"), \
                     patch.object(p,"render_once",side_effect=overflow_then_backup), \
                     patch.object(p,"encrypt",side_effect=lambda f,d,pw:d.write_bytes(b"7z-test")):
                    p.main()
            finally:
                dest_file.unlink(missing_ok=True)
        self.assertEqual(render_calls,["akhlaq-06","akhlaq-06","iman-07"])
        orig_rows=[dict(x) for x in db.execute("SELECT stage,outcome FROM execution_logs WHERE run_id=? ORDER BY log_id",[daily_backup.review_key(date,orig)]).fetchall()]
        alt_rows=[dict(x) for x in db.execute("SELECT stage,outcome FROM execution_logs WHERE run_id=? ORDER BY log_id",[daily_backup.review_key(date,backup)]).fetchall()]
        self.assertIn({"stage":"PHASE15_LOCAL_LAYOUT_V3","outcome":"STARTED"},orig_rows)
        self.assertEqual(alt_rows[-1],{"stage":p.RENDER,"outcome":"ENCRYPTED_REVIEW_READY"})
        # Non-overflow font error must still raise and never silently switch to backup.
        db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",["PHASE14-2099-01-01",p.canonical({**orig,"date":"2099-01-01"})])
        try:
            with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
                 patch.object(p,"target_date",return_value="2099-01-01"), \
                 patch.object(p,"secret",return_value="tok"), \
                 patch.object(p,"find_db",return_value="db-id"), \
                 patch.object(p,"remote",side_effect=fake_remote), \
                 patch.object(p,"build",return_value={"fake":True}), \
                 patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
                 patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
                 patch.object(p,"review_critic",return_value={"decision":"PASS","checks":{},"issues":[]}), \
                 patch.object(p.background,"generate",side_effect=lambda bgpath,**kw:(bgpath.mkdir(exist_ok=True),p.Image.new("RGB",(1080,1350),"#12382d").save(bgpath/"background.jpg"))), \
                 patch.object(p,"render_once",side_effect=p.background.VisualError("Required font missing: Amiri")):
                with self.assertRaises(p.background.VisualError):
                    p.main()
        finally:
            db.close()
    def test_flux_smoke_error_falls_back_to_local_gradient_and_recovers_prior_hold(self):
        import datetime as dt, json, sqlite3
        from unittest.mock import patch
        import daily_backup
        db=sqlite3.connect(":memory:");db.row_factory=sqlite3.Row
        db.executescript("""
            CREATE TABLE execution_logs(log_id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT,stage TEXT,outcome TEXT,detail TEXT);
            CREATE TABLE posts(post_id TEXT,publish_date TEXT,state TEXT);
            CREATE TABLE topics(topic_id TEXT,enabled INTEGER);
            CREATE TABLE source_registry(source_id TEXT,rights_status TEXT,social_media_allowed INTEGER,roman_script_allowed INTEGER,commercial_allowed INTEGER,evidence_id TEXT,source_version TEXT);
        """)
        for s in ("tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"):
            db.execute("INSERT INTO source_registry VALUES(?,'APPROVED',1,0,0,'ev-1','1.0')",[s])
        date=p.target_date(dt.datetime.now(dt.timezone.utc))
        writer={"status":"DRAFT","title":"Takabbur se bachein, narmi apnaein","introduction":"Takabbur dil ko sakht karta hai aur narmi izzat barhati hai.","understanding":"Quran aur Sahih Hadith narmi aur aazizi ikhtiyar karne ki taleem dete hain.","actions":["Baat cheet mein aazizi rakhein","Doosron ki izzat karein","Ghusse mein narmi apnaein"],"caption":"Aazizi aur narmi behtareen akhlaq hain.","alt_text":["Taaruf","Quran","Hadith","Samajh","Amal"],"cta":"Rozana narmi ke saath baat karein.","hashtags":["#DeenFlowAI","#Akhlaq","#Aazizi"]}
        orig={"date":date,"topic_id":"akhlaq-06","writer":writer,"source_metadata":{"ayah_id":"31:18","hadith_provider_id":"5497"},"caption_preview":"cap","alias_status":"VERIFIED","publishable":False,"scope":"PRIVATE_REVIEW_ONLY","production_gates":"HOLD"}
        key=daily_backup.review_key(date,orig)
        ok_slides=[{"position":1,"sha256":"a"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":[]},{"position":6,"sha256":"b"*64,"dimensions":[1080,1350],"bytes":1000,"evidence_fields":["source_notices"],"notice_sha256":"c"*64}]
        def fake_remote(_db,_tok,sql,params=None):
            cur=db.execute(sql,params or []);out=[dict(x) for x in cur.fetchall()];db.commit();return out
        try:
            # Case 1: Fresh Flux Cloudflare HTTP error falls back immediately to local gradient.
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",["PHASE14-"+date,p.canonical(orig)])
            db.commit()
            dest_file=p.ROOT/"phase15-review-encrypted.7z"
            try:
                with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
                     patch.object(p,"secret",return_value="tok"), \
                     patch.object(p,"find_db",return_value="db-id"), \
                     patch.object(p,"remote",side_effect=fake_remote), \
                     patch.object(p,"build",return_value={"fake":True}), \
                     patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
                     patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
                     patch.object(p,"review_critic",return_value={"decision":"PASS","checks":{},"issues":[]}), \
                     patch.object(p.background,"generate",side_effect=p.SmokeError("Cloudflare HTTP 500; inspect permissions")), \
                     patch.object(p,"tanzil_notice",return_value=b"tz"), \
                     patch.object(p,"render_once",return_value=ok_slides), \
                     patch.object(p,"encrypt",side_effect=lambda f,d,pw:d.write_bytes(b"7z-test")):
                    p.main()
            finally:
                dest_file.unlink(missing_ok=True)
            rows=[dict(x) for x in db.execute("SELECT stage,outcome FROM execution_logs WHERE run_id=? ORDER BY log_id",[key]).fetchall()]
            self.assertEqual(rows[-1],{"stage":p.RENDER,"outcome":"ENCRYPTED_REVIEW_READY"})
            # Case 2: Prior stuck SmokeError HOLD with admitted image recovers on PHASE15_LOCAL_LAYOUT_V3.
            d2="2098-01-01"
            d2_orig={**orig,"date":d2}
            d2_dig=p.sha(p.canonical(d2_orig).encode())
            d2_key=daily_backup.review_key(d2,d2_orig)
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",["PHASE14-"+d2,p.canonical(d2_orig)])
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE9_AI_ADMISSION','ADMITTED',?)",["ADM-1",p.canonical({"post_date":d2,"role":"image","estimated_neurons":1000})])
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'HOLD',?)",[d2_key,p.RENDER,p.canonical({"draft_sha256":d2_dig,"reason":"SmokeError"})])
            db.commit()
            try:
                with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
                     patch.object(p,"target_date",return_value=d2), \
                     patch.object(p,"secret",return_value="tok"), \
                     patch.object(p,"find_db",return_value="db-id"), \
                     patch.object(p,"remote",side_effect=fake_remote), \
                     patch.object(p,"build",return_value={"fake":True}), \
                     patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
                     patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
                     patch.object(p,"review_critic",return_value={"decision":"PASS","checks":{},"issues":[]}), \
                     patch.object(p,"tanzil_notice",return_value=b"tz"), \
                     patch.object(p,"render_once",return_value=ok_slides), \
                     patch.object(p,"encrypt",side_effect=lambda f,d,pw:d.write_bytes(b"7z-test")):
                    p.main()
            finally:
                dest_file.unlink(missing_ok=True)
            rows2=[dict(x) for x in db.execute("SELECT stage,outcome FROM execution_logs WHERE run_id=? ORDER BY log_id",[d2_key]).fetchall()]
            self.assertIn({"stage":"PHASE15_LOCAL_LAYOUT_V3","outcome":"STARTED"},rows2)
            self.assertEqual(rows2[-1],{"stage":p.RENDER,"outcome":"ENCRYPTED_REVIEW_READY"})
            # Case 3: Prior SmokeError HOLD with zero image admissions (budget denied pre-insert) also recovers.
            d3="2097-01-01"
            d3_orig={**orig,"date":d3}
            d3_dig=p.sha(p.canonical(d3_orig).encode())
            d3_key=daily_backup.review_key(d3,d3_orig)
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PHASE14_PRIVATE_GENERATION','DRAFT_REVIEW_REQUIRED',?)",["PHASE14-"+d3,p.canonical(d3_orig)])
            db.execute("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,'HOLD',?)",[d3_key,p.RENDER,p.canonical({"draft_sha256":d3_dig,"reason":"SmokeError"})])
            db.commit()
            try:
                with patch.dict("os.environ",{"DEENFLOW_REVIEW_PASSWORD":"test-review-password-32chars-minimum-123","GITHUB_RUN_ID":"999"},clear=False), \
                     patch.object(p,"target_date",return_value=d3), \
                     patch.object(p,"secret",return_value="tok"), \
                     patch.object(p,"find_db",return_value="db-id"), \
                     patch.object(p,"remote",side_effect=fake_remote), \
                     patch.object(p,"build",return_value={"fake":True}), \
                     patch.object(p,"exact_sources",return_value=({"source_notice":"qn","arabic":"ar","urdu":"ur","attribution":"qa"},{"source_notice":"hn","version":"1.0"})), \
                     patch.object(p,"summaries",return_value={"quran":"qs","hadith":"hs"}), \
                     patch.object(p,"review_critic",return_value={"decision":"PASS","checks":{},"issues":[]}), \
                     patch.object(p,"tanzil_notice",return_value=b"tz"), \
                     patch.object(p,"render_once",return_value=ok_slides), \
                     patch.object(p,"encrypt",side_effect=lambda f,d,pw:d.write_bytes(b"7z-test")):
                    p.main()
            finally:
                dest_file.unlink(missing_ok=True)
            rows3=[dict(x) for x in db.execute("SELECT stage,outcome FROM execution_logs WHERE run_id=? ORDER BY log_id",[d3_key]).fetchall()]
            self.assertIn({"stage":"PHASE15_LOCAL_LAYOUT_V3","outcome":"STARTED"},rows3)
            self.assertEqual(rows3[-1],{"stage":p.RENDER,"outcome":"ENCRYPTED_REVIEW_READY"})
        finally:
            db.close()
if __name__=="__main__":unittest.main()
