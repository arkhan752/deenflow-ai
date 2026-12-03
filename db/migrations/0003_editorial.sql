-- Phase 7: isolated private draft and reviewed relationship registry.
CREATE TABLE IF NOT EXISTS editorial_drafts (
  draft_id TEXT PRIMARY KEY NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('SYNTHETIC','VERIFIED_SOURCE')),
  evidence_sha256 TEXT NOT NULL CHECK(length(evidence_sha256)=64 AND evidence_sha256 NOT GLOB '*[^a-f0-9]*'),
  draft_sha256 TEXT NOT NULL CHECK(length(draft_sha256)=64 AND draft_sha256 NOT GLOB '*[^a-f0-9]*'),
  writer_json TEXT NOT NULL CHECK(json_valid(writer_json)),
  draft_json TEXT NOT NULL CHECK(json_valid(draft_json) AND json_extract(draft_json,'$.publishable') IS 0 AND json_extract(draft_json,'$.mode') IS 'DRY_RUN' AND json_array_length(draft_json,'$.slides') IS 5),
  writer_model TEXT NOT NULL,
  writer_prompt_sha256 TEXT NOT NULL,
  critic_model TEXT,
  critic_prompt_sha256 TEXT,
  critic_json TEXT CHECK(critic_json IS NULL OR json_valid(critic_json)),
  state TEXT NOT NULL CHECK(state IN ('DRAFT','CRITIC_PASS','REJECTED','HOLD')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  reviewed_at TEXT,
  CHECK(kind<>'SYNTHETIC' OR draft_id LIKE 'SYNTH-%'),
  CHECK(state<>'CRITIC_PASS' OR (critic_json IS NOT NULL AND critic_model IS NOT NULL AND critic_prompt_sha256 IS NOT NULL AND reviewed_at IS NOT NULL))
);
CREATE TRIGGER IF NOT EXISTS editorial_draft_immutable
BEFORE UPDATE OF draft_id,kind,evidence_sha256,draft_sha256,writer_json,draft_json,writer_model,writer_prompt_sha256 ON editorial_drafts
BEGIN SELECT RAISE(ABORT,'immutable editorial draft'); END;
CREATE TRIGGER IF NOT EXISTS editorial_review_once
BEFORE UPDATE OF state,critic_model,critic_prompt_sha256,critic_json,reviewed_at ON editorial_drafts
WHEN OLD.state<>'DRAFT'
BEGIN SELECT RAISE(ABORT,'editorial verdict already recorded'); END;
CREATE TABLE IF NOT EXISTS editorial_relationships (
  relationship_id TEXT PRIMARY KEY NOT NULL,
  topic_id TEXT NOT NULL REFERENCES topics(topic_id),
  ayah_id TEXT NOT NULL,
  canonical_hadith_id TEXT NOT NULL,
  evidence_sha256 TEXT NOT NULL,
  relationship_kind TEXT NOT NULL CHECK(relationship_kind IN ('DIRECT','THEMATIC')),
  reviewed_brief TEXT NOT NULL,
  evidence_links_json TEXT NOT NULL CHECK(json_valid(evidence_links_json)),
  status TEXT NOT NULL CHECK(status IN ('CANDIDATE','APPROVED','REVOKED')),
  reviewer_id TEXT,
  reviewed_at TEXT,
  CHECK(status<>'APPROVED' OR (reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL))
);
