-- Phase 4: daily briefings.

CREATE TABLE briefings (
  id                  INTEGER PRIMARY KEY AUTOINCREMENT,
  date                TEXT    NOT NULL UNIQUE,     -- briefing date in the display time zone (YYYY-MM-DD)
  status              TEXT    NOT NULL,            -- generating | ready | quiet | failed
  window_start        TEXT    NOT NULL,
  window_end          TEXT    NOT NULL,
  item_count          INTEGER NOT NULL DEFAULT 0,
  big_picture         TEXT,                        -- null when too few items to generalise from
  big_picture_refs    TEXT    NOT NULL DEFAULT '[]', -- discovery ids the big picture draws on
  build_of_day_json   TEXT,                        -- null when nothing worth building
  markdown            TEXT,                        -- rendered briefing (archive + notifications)
  generation          TEXT,                        -- model | fallback | none
  model               TEXT,
  prompt_version      TEXT,
  error               TEXT,
  created_at          TEXT    NOT NULL,
  generated_at        TEXT
);

CREATE TABLE briefing_items (
  briefing_id     INTEGER NOT NULL REFERENCES briefings(id) ON DELETE CASCADE,
  discovery_id    INTEGER NOT NULL REFERENCES discoveries(id) ON DELETE CASCADE,
  position        INTEGER NOT NULL,
  older           INTEGER NOT NULL DEFAULT 0,      -- 1 if published 24–48 h before the briefing (backfill)
  why_it_matters  TEXT    NOT NULL,
  newly_possible  TEXT    NOT NULL,
  what_to_learn   TEXT    NOT NULL,
  what_to_build   TEXT    NOT NULL,
  PRIMARY KEY (briefing_id, discovery_id)
);
CREATE INDEX idx_briefing_items_discovery ON briefing_items(discovery_id);
