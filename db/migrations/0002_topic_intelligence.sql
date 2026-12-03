-- Phase 6 additive migration. Preserve existing Phase 3 tables and rows.
CREATE TABLE IF NOT EXISTS topic_concepts (
  topic_id TEXT PRIMARY KEY NOT NULL REFERENCES topics(topic_id),
  concept_id TEXT NOT NULL,
  research_objective TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS topic_selection_runs (
  run_id TEXT PRIMARY KEY NOT NULL,
  target_date TEXT NOT NULL CHECK(length(target_date)=10 AND date(target_date,'+0 days')=target_date),
  random_seed TEXT NOT NULL,
  candidate_pool_json TEXT NOT NULL CHECK(json_valid(candidate_pool_json)),
  rejection_reasons_json TEXT NOT NULL CHECK(json_valid(rejection_reasons_json)),
  selected_topic_id TEXT REFERENCES topics(topic_id),
  status TEXT NOT NULL CHECK(status IN ('SELECTED','HOLD','SKIP_POST')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS post_topic_metadata (
  post_id TEXT PRIMARY KEY NOT NULL REFERENCES posts(post_id),
  concept_id TEXT NOT NULL,
  visual_sha256 TEXT NOT NULL CHECK(length(visual_sha256)=64 AND visual_sha256 NOT GLOB '*[^a-f0-9]*'),
  semantic_text_sha256 TEXT NOT NULL CHECK(length(semantic_text_sha256)=64 AND semantic_text_sha256 NOT GLOB '*[^a-f0-9]*'),
  embedding_model TEXT NOT NULL,
  embedding_json TEXT NOT NULL CHECK(json_valid(embedding_json) AND json_type(embedding_json)='array'),
  similarity_status TEXT NOT NULL CHECK(similarity_status IN ('PASS','HOLD','REJECT')),
  source_relevance_status TEXT NOT NULL CHECK(source_relevance_status IN ('PASS','HOLD','REJECT'))
);
CREATE TABLE IF NOT EXISTS hadith_alias_registry (
  source_id TEXT NOT NULL REFERENCES source_registry(source_id),
  source_record_id TEXT NOT NULL,
  canonical_id TEXT NOT NULL,
  collection_reference TEXT NOT NULL,
  evidence_id TEXT NOT NULL,
  reviewed_at TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('VERIFIED','REVOKED')),
  PRIMARY KEY(source_id,source_record_id)
);
CREATE INDEX IF NOT EXISTS idx_topic_concept ON topic_concepts(concept_id);
CREATE INDEX IF NOT EXISTS idx_post_metadata_concept ON post_topic_metadata(concept_id);
CREATE INDEX IF NOT EXISTS idx_post_metadata_visual ON post_topic_metadata(visual_sha256);
CREATE INDEX IF NOT EXISTS idx_hadith_alias_canonical ON hadith_alias_registry(canonical_id);
CREATE TRIGGER IF NOT EXISTS phase6_reservation_gate
BEFORE INSERT ON reservations
BEGIN
  SELECT CASE WHEN NOT EXISTS (
    SELECT 1 FROM post_topic_metadata m JOIN posts p ON p.post_id=m.post_id
    JOIN topic_concepts c ON c.topic_id=p.topic_id AND c.concept_id=m.concept_id
    WHERE m.post_id=NEW.post_id AND m.similarity_status='PASS' AND m.source_relevance_status='PASS'
  ) THEN RAISE(ABORT,'phase6 metadata or verification missing') END;
  SELECT CASE WHEN EXISTS (
    SELECT 1 FROM posts p JOIN post_topic_metadata m ON m.post_id=p.post_id
    JOIN post_topic_metadata n ON n.post_id=NEW.post_id
    WHERE p.post_id<>NEW.post_id AND m.concept_id=n.concept_id
    AND abs(julianday(p.publish_date)-julianday(NEW.publish_date))<14
    AND (p.state='PUBLISHED' OR EXISTS (SELECT 1 FROM reservations r WHERE r.post_id=p.post_id))
  ) THEN RAISE(ABORT,'concept cooldown') END;
  SELECT CASE WHEN EXISTS (
    SELECT 1 FROM posts p JOIN post_topic_metadata m ON m.post_id=p.post_id
    JOIN post_topic_metadata n ON n.post_id=NEW.post_id
    WHERE p.post_id<>NEW.post_id AND m.visual_sha256=n.visual_sha256
    AND abs(julianday(p.publish_date)-julianday(NEW.publish_date))<=1
    AND (p.state='PUBLISHED' OR EXISTS (SELECT 1 FROM reservations r WHERE r.post_id=p.post_id))
  ) THEN RAISE(ABORT,'consecutive visual duplicate') END;
  SELECT CASE WHEN EXISTS (
    SELECT 1 FROM posts p WHERE p.post_id<>NEW.post_id AND
    (p.state='PUBLISHED' OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=p.post_id))
    AND NOT EXISTS (SELECT 1 FROM post_topic_metadata m WHERE m.post_id=p.post_id)
  ) THEN RAISE(ABORT,'historical metadata incomplete') END;
END;
CREATE TRIGGER IF NOT EXISTS phase6_hadith_alias_gate
BEFORE INSERT ON used_hadiths
BEGIN
  SELECT CASE WHEN NOT EXISTS (
    SELECT 1 FROM hadith_alias_registry a WHERE a.source_id=NEW.source_id
    AND a.source_record_id=NEW.source_record_id AND a.canonical_id=NEW.canonical_id
    AND a.collection_reference=NEW.collection_reference AND a.status='VERIFIED'
  ) THEN RAISE(ABORT,'verified hadith alias missing') END;
END;
CREATE TRIGGER IF NOT EXISTS phase6_metadata_immutable
BEFORE UPDATE ON post_topic_metadata
WHEN EXISTS(SELECT 1 FROM reservations WHERE post_id=OLD.post_id)
OR EXISTS(SELECT 1 FROM posts WHERE post_id=OLD.post_id AND state='PUBLISHED')
BEGIN SELECT RAISE(ABORT,'reserved metadata immutable'); END;
CREATE TRIGGER IF NOT EXISTS phase6_metadata_delete_guard
BEFORE DELETE ON post_topic_metadata
WHEN EXISTS(SELECT 1 FROM reservations WHERE post_id=OLD.post_id)
OR EXISTS(SELECT 1 FROM posts WHERE post_id=OLD.post_id AND state='PUBLISHED')
BEGIN SELECT RAISE(ABORT,'reserved metadata immutable'); END;
-- The application must still verify complete semantic history, source rights,
-- relevance, exact text hashes and aliases before atomic reservation. HTTP reserve
-- remains locked until Phase 7+ integrates those gates.
