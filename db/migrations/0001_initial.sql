-- DeenFlow AI Phase 3: initial SQLite/D1 schema; no religious fixtures.
-- Timestamps UTC ISO-8601; publish_date is the intended Asia/Kolkata calendar date.
CREATE TABLE IF NOT EXISTS topics (
  topic_id TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL, category TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS source_registry (
  source_id TEXT PRIMARY KEY NOT NULL, provider TEXT NOT NULL, edition TEXT NOT NULL,
  translator TEXT, publisher TEXT, source_url TEXT NOT NULL, terms_url TEXT NOT NULL,
  license_name TEXT, source_version TEXT, payload_sha256 TEXT,
  rights_status TEXT NOT NULL DEFAULT 'PENDING' CHECK(rights_status IN ('PENDING','APPROVED','REVOKED','DENIED')),
  roman_script_allowed INTEGER NOT NULL DEFAULT 0 CHECK(roman_script_allowed IN (0,1)),
  social_media_allowed INTEGER NOT NULL DEFAULT 0 CHECK(social_media_allowed IN (0,1)),
  commercial_allowed INTEGER NOT NULL DEFAULT 0 CHECK(commercial_allowed IN (0,1)),
  evidence_id TEXT, reviewed_at TEXT,
  CHECK(rights_status <> 'APPROVED' OR (evidence_id IS NOT NULL AND reviewed_at IS NOT NULL AND source_version IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS posts (
  post_id TEXT PRIMARY KEY NOT NULL, topic_id TEXT NOT NULL REFERENCES topics(topic_id),
  publish_date TEXT NOT NULL CHECK(length(publish_date)=10 AND date(publish_date,'+0 days') IS NOT NULL AND date(publish_date,'+0 days')=publish_date),
  state TEXT NOT NULL DEFAULT 'DRAFT' CHECK(state IN ('DRAFT','READY','PUBLISHING','PUBLISHED','REJECTED','FAILED','PUBLISH_UNCERTAIN')),
  idempotency_key TEXT NOT NULL UNIQUE, manifest_sha256 TEXT, instagram_media_id TEXT UNIQUE,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  published_at TEXT,
  CHECK(state <> 'PUBLISHED' OR (instagram_media_id IS NOT NULL AND published_at IS NOT NULL))
);
-- References are conservatively locked from reservation onward.
-- Release only after confirmed non-publication via future authenticated Worker.
CREATE TABLE IF NOT EXISTS used_ayahs (
  ayah_id TEXT PRIMARY KEY NOT NULL, post_id TEXT NOT NULL REFERENCES posts(post_id),
  source_id TEXT NOT NULL REFERENCES source_registry(source_id),
  text_sha256 TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS used_hadiths (
  canonical_id TEXT PRIMARY KEY NOT NULL, post_id TEXT NOT NULL REFERENCES posts(post_id),
  source_id TEXT NOT NULL REFERENCES source_registry(source_id),
  source_record_id TEXT NOT NULL, collection_reference TEXT NOT NULL,
  grade TEXT NOT NULL CHECK(grade='صحيح'), text_sha256 TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE(source_id,source_record_id)
);
CREATE TABLE IF NOT EXISTS reservations (
  publish_date TEXT PRIMARY KEY NOT NULL, post_id TEXT NOT NULL UNIQUE REFERENCES posts(post_id),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS verification_logs (
  log_id INTEGER PRIMARY KEY, post_id TEXT NOT NULL REFERENCES posts(post_id),
  gate TEXT NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN ('PASS','FAIL','HOLD')),
  detail TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS execution_logs (
  log_id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, stage TEXT NOT NULL, outcome TEXT NOT NULL,
  detail TEXT, created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_posts_topic_date ON posts(topic_id,publish_date);
CREATE INDEX IF NOT EXISTS idx_posts_state_date ON posts(state,publish_date);
CREATE INDEX IF NOT EXISTS idx_ayah_post ON used_ayahs(post_id);
CREATE INDEX IF NOT EXISTS idx_hadith_post ON used_hadiths(post_id);
CREATE INDEX IF NOT EXISTS idx_verify_post ON verification_logs(post_id,gate);
CREATE INDEX IF NOT EXISTS idx_execution_run ON execution_logs(run_id);
CREATE TRIGGER IF NOT EXISTS reservation_date_and_cooldown
BEFORE INSERT ON reservations
BEGIN
  SELECT CASE WHEN NOT EXISTS (
    SELECT 1 FROM posts WHERE post_id=NEW.post_id AND publish_date=NEW.publish_date AND state='DRAFT'
  ) THEN RAISE(ABORT,'invalid draft reservation') END;
  SELECT CASE WHEN EXISTS (
    SELECT 1 FROM posts p JOIN posts n ON n.post_id=NEW.post_id
    WHERE p.post_id<>n.post_id AND p.topic_id=n.topic_id
      AND abs(julianday(p.publish_date)-julianday(n.publish_date))<7
      AND (p.state='PUBLISHED' OR EXISTS (SELECT 1 FROM reservations r WHERE r.post_id=p.post_id))
  ) THEN RAISE(ABORT,'topic cooldown') END;
END;
CREATE TRIGGER IF NOT EXISTS post_identity_immutable
BEFORE UPDATE OF post_id,topic_id,publish_date,idempotency_key ON posts
BEGIN
  SELECT RAISE(ABORT,'immutable post identity');
END;
-- Future Worker must use atomic D1 batch for reservation + references and
-- enforce rights, state machine, approved manifest, reconciliation and release.
