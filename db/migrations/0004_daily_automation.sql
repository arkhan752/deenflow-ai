-- Phase 9 isolated dry-run records. Never reserve production scripture here.
CREATE TABLE IF NOT EXISTS daily_generation_runs (
  run_id TEXT PRIMARY KEY NOT NULL,
  target_date TEXT NOT NULL CHECK(length(target_date)=10 AND date(target_date,'+0 days') IS target_date),
  git_sha TEXT NOT NULL CHECK(length(git_sha)=40 AND git_sha NOT GLOB '*[^a-f0-9]*'),
  mode TEXT NOT NULL CHECK(mode='DRY_RUN'),
  topic_id TEXT REFERENCES topics(topic_id),
  history_sha256 TEXT NOT NULL CHECK(length(history_sha256)=64 AND history_sha256 NOT GLOB '*[^a-f0-9]*'),
  gate_report_json TEXT NOT NULL CHECK(json_valid(gate_report_json)),
  state TEXT NOT NULL CHECK(state IN ('HOLD','SKIP_POST')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS dry_run_reservations (
  target_date TEXT PRIMARY KEY NOT NULL CHECK(length(target_date)=10 AND date(target_date,'+0 days') IS target_date),
  run_id TEXT NOT NULL UNIQUE REFERENCES daily_generation_runs(run_id),
  manifest_sha256 TEXT NOT NULL CHECK(length(manifest_sha256)=64 AND manifest_sha256 NOT GLOB '*[^a-f0-9]*'),
  manifest_json TEXT NOT NULL CHECK(json_valid(manifest_json) AND json_extract(manifest_json,'$.kind') IS 'SYNTHETIC' AND json_extract(manifest_json,'$.publishable') IS 0 AND json_extract(manifest_json,'$.status') IS 'DRY_RUN' AND json_extract(manifest_json,'$.post_date') IS target_date AND json_array_length(manifest_json,'$.slides') IS 5),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TRIGGER IF NOT EXISTS phase9_dry_reservation_match
BEFORE INSERT ON dry_run_reservations
BEGIN
 SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM daily_generation_runs WHERE run_id=NEW.run_id AND target_date=NEW.target_date AND mode='DRY_RUN' AND state='HOLD') THEN RAISE(ABORT,'dry run mismatch') END;
END;
CREATE TRIGGER IF NOT EXISTS phase9_dry_reservation_immutable
BEFORE UPDATE ON dry_run_reservations
BEGIN SELECT RAISE(ABORT,'immutable dry run reservation'); END;
CREATE TRIGGER IF NOT EXISTS phase9_daily_run_immutable
BEFORE UPDATE ON daily_generation_runs
BEGIN SELECT RAISE(ABORT,'immutable generation audit'); END;
