-- Phase 1: source collection.
-- Later phases add discoveries, scores, trends, briefings, etc. in new migrations.

CREATE TABLE sources (
  id                    INTEGER PRIMARY KEY AUTOINCREMENT,
  slug                  TEXT    NOT NULL UNIQUE,
  name                  TEXT    NOT NULL,
  type                  TEXT    NOT NULL,          -- connector type: rss | arxiv | hn | github_search | github_releases
  url                   TEXT    NOT NULL,
  category              TEXT    NOT NULL,          -- ai_labs | dev_tools | research | infrastructure | emerging
  organization          TEXT,                      -- publisher (e.g. "Cloudflare"); null for aggregators
  config_json           TEXT    NOT NULL DEFAULT '{}',
  enabled               INTEGER NOT NULL DEFAULT 1,
  poll_interval_min     INTEGER NOT NULL DEFAULT 120,
  last_polled_at        TEXT,
  last_success_at       TEXT,
  last_status           TEXT,                      -- ok | not_modified | error
  last_error            TEXT,
  last_item_count       INTEGER,
  etag                  TEXT,
  last_modified         TEXT,
  consecutive_failures  INTEGER NOT NULL DEFAULT 0,
  paused_reason         TEXT,                      -- set when auto-paused after repeated failures
  created_at            TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at            TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE raw_items (
  id                       INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id                INTEGER NOT NULL REFERENCES sources(id),
  external_id              TEXT    NOT NULL,       -- stable id from the source (guid, arXiv id, HN id, repo id...)
  url                      TEXT    NOT NULL,
  canonical_url            TEXT    NOT NULL,
  url_hash                 TEXT    NOT NULL,
  title                    TEXT    NOT NULL,
  normalized_title         TEXT    NOT NULL,
  author                   TEXT,
  published_at             TEXT,                   -- ISO-8601 UTC, only ever taken from the source
  published_at_confidence  TEXT    NOT NULL,       -- source | missing
  fetched_at               TEXT    NOT NULL,
  content_excerpt          TEXT    NOT NULL DEFAULT '',
  content_hash             TEXT,
  metrics_json             TEXT    NOT NULL DEFAULT '{}',  -- stars, points, comments...
  discussion_url           TEXT,                   -- e.g. HN thread for a linked article
  status                   TEXT    NOT NULL DEFAULT 'new', -- new | duplicate | triaged_out | queued | analyzed | failed
  duplicate_of             INTEGER REFERENCES raw_items(id),
  duplicate_reason         TEXT,                   -- url | content | title
  error                    TEXT,
  UNIQUE (source_id, external_id)
);

CREATE INDEX idx_raw_items_url_hash     ON raw_items(url_hash);
CREATE INDEX idx_raw_items_content_hash ON raw_items(content_hash);
CREATE INDEX idx_raw_items_status       ON raw_items(status);
CREATE INDEX idx_raw_items_published    ON raw_items(published_at);
CREATE INDEX idx_raw_items_fetched      ON raw_items(fetched_at);

CREATE TABLE job_runs (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  kind         TEXT NOT NULL,                     -- schedule | collect
  subject      TEXT,                              -- e.g. source slug
  started_at   TEXT NOT NULL,
  finished_at  TEXT,
  status       TEXT NOT NULL,                     -- running | ok | error
  stats_json   TEXT NOT NULL DEFAULT '{}',
  error        TEXT
);

CREATE INDEX idx_job_runs_kind_started ON job_runs(kind, started_at);
