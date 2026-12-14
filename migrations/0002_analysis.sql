-- Phase 2: AI triage, deep analysis, evidence, scoring, opportunities.
--
-- raw_items.status lifecycle after this migration:
--   new -> queued_triage -> triaged_out | triaged_in -> queued_analysis -> analyzed | failed
--   (duplicate items never enter the pipeline)

ALTER TABLE raw_items ADD COLUMN triage_json TEXT;
ALTER TABLE raw_items ADD COLUMN triage_priority INTEGER;
ALTER TABLE raw_items ADD COLUMN queued_at TEXT;
ALTER TABLE raw_items ADD COLUMN analysis_attempts INTEGER NOT NULL DEFAULT 0;
-- Article text fetched from the item URL when the feed only had a short summary.
ALTER TABLE raw_items ADD COLUMN full_text TEXT;

CREATE INDEX idx_raw_items_status_priority ON raw_items(status, triage_priority);

CREATE TABLE discoveries (
  id                    INTEGER PRIMARY KEY AUTOINCREMENT,
  slug                  TEXT    NOT NULL UNIQUE,
  primary_item_id       INTEGER NOT NULL UNIQUE REFERENCES raw_items(id),
  title                 TEXT    NOT NULL,
  category              TEXT    NOT NULL,
  organization          TEXT,
  published_at          TEXT,                 -- copied from the source item, never from the model
  what_happened         TEXT    NOT NULL,
  simple_explanation    TEXT    NOT NULL,
  problem               TEXT    NOT NULL,
  previous_limitation   TEXT    NOT NULL,
  new_capability        TEXT    NOT NULL,
  how_it_works          TEXT    NOT NULL,
  why_it_matters        TEXT    NOT NULL,
  applications_json     TEXT    NOT NULL DEFAULT '[]',
  limitations_json      TEXT    NOT NULL DEFAULT '[]',
  learn_next_json       TEXT    NOT NULL DEFAULT '[]',
  confidence            TEXT    NOT NULL,     -- low | medium | high
  confidence_reason     TEXT,
  composite_score       REAL    NOT NULL,
  is_breakthrough       INTEGER NOT NULL DEFAULT 0,
  is_cloudflare         INTEGER NOT NULL DEFAULT 0,
  verified_claims       INTEGER NOT NULL DEFAULT 0,
  unverified_claims     INTEGER NOT NULL DEFAULT 0,
  model                 TEXT    NOT NULL,
  prompt_version        TEXT    NOT NULL,
  analyzed_at           TEXT    NOT NULL,
  updated_at            TEXT    NOT NULL
);
CREATE INDEX idx_discoveries_published ON discoveries(published_at);
CREATE INDEX idx_discoveries_score     ON discoveries(composite_score);
CREATE INDEX idx_discoveries_category  ON discoveries(category);

-- Every raw item that reports this discovery.
CREATE TABLE discovery_sources (
  discovery_id  INTEGER NOT NULL REFERENCES discoveries(id) ON DELETE CASCADE,
  item_id       INTEGER NOT NULL REFERENCES raw_items(id),
  role          TEXT    NOT NULL,             -- primary | corroborating | discussion
  PRIMARY KEY (discovery_id, item_id)
);
CREATE INDEX idx_discovery_sources_item ON discovery_sources(item_id);

-- Traceability: each statement the model made, with the quote it cited and whether the quote was found in the source.
CREATE TABLE claims (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  discovery_id   INTEGER NOT NULL REFERENCES discoveries(id) ON DELETE CASCADE,
  field          TEXT    NOT NULL,            -- what_happened | problem | ... | key_fact | limitation
  text           TEXT    NOT NULL,
  evidence_quote TEXT,
  verified       INTEGER NOT NULL             -- 1 = quote found verbatim (normalised) in source text
);
CREATE INDEX idx_claims_discovery ON claims(discovery_id);

CREATE TABLE scores (
  discovery_id  INTEGER NOT NULL REFERENCES discoveries(id) ON DELETE CASCADE,
  dimension     TEXT    NOT NULL,             -- novelty | technical_significance | practical_usefulness | adoption | potential_impact | emerging_relevance
  value         REAL    NOT NULL,             -- 0..10
  rationale     TEXT    NOT NULL,
  method        TEXT    NOT NULL,             -- llm | computed | llm+computed
  PRIMARY KEY (discovery_id, dimension)
);

CREATE TABLE tags (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  name  TEXT NOT NULL UNIQUE
);
CREATE TABLE discovery_tags (
  discovery_id  INTEGER NOT NULL REFERENCES discoveries(id) ON DELETE CASCADE,
  tag_id        INTEGER NOT NULL REFERENCES tags(id),
  PRIMARY KEY (discovery_id, tag_id)
);
CREATE INDEX idx_discovery_tags_tag ON discovery_tags(tag_id);

CREATE TABLE opportunities (
  id                 INTEGER PRIMARY KEY AUTOINCREMENT,
  discovery_id       INTEGER REFERENCES discoveries(id) ON DELETE CASCADE,
  trend_id           INTEGER,                 -- Phase 6
  title              TEXT NOT NULL,
  opportunity_type   TEXT NOT NULL,           -- replace_service | automate_workflow | reduce_cost | new_product | combination
  problem            TEXT NOT NULL,
  target_user        TEXT NOT NULL,
  solution           TEXT NOT NULL,
  technologies_json  TEXT NOT NULL DEFAULT '[]',
  mvp_scope          TEXT NOT NULL,
  difficulty         TEXT NOT NULL,           -- S | M | L
  limitations        TEXT NOT NULL,
  created_at         TEXT NOT NULL
);
CREATE INDEX idx_opportunities_discovery ON opportunities(discovery_id);

-- Every model call, for cost measurement and daily budgets.
CREATE TABLE ai_calls (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  stage          TEXT    NOT NULL,            -- triage | analysis
  model          TEXT    NOT NULL,
  subject        TEXT,                        -- item id(s)
  status         TEXT    NOT NULL,            -- ok | invalid_output | error
  input_tokens   INTEGER,
  output_tokens  INTEGER,
  latency_ms     INTEGER,
  error          TEXT,
  created_at     TEXT    NOT NULL
);
CREATE INDEX idx_ai_calls_stage_created ON ai_calls(stage, created_at);
