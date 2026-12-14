-- Phase 3: saved discoveries.
CREATE TABLE bookmarks (
  discovery_id  INTEGER PRIMARY KEY REFERENCES discoveries(id) ON DELETE CASCADE,
  note          TEXT,
  created_at    TEXT NOT NULL
);
CREATE INDEX idx_bookmarks_created ON bookmarks(created_at);
