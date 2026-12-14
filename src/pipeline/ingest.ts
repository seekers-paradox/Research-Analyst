import { validatePublishedAt } from "../lib/dates";
import { sha256Hex } from "../lib/hash";
import { canonicalizeUrl } from "../lib/url";
import { normalizeForCompare, titleSimilarity, truncate } from "../lib/text";
import type { NormalizedItem, SourceRow } from "../sources/types";

/** Stored excerpt size: what the analyser will see in Phase 2. */
export const EXCERPT_MAX_CHARS = 8000;
/** Content shorter than this is too generic to hash for duplicate detection. */
const MIN_HASHABLE_CONTENT = 200;
/** Title-based duplicate detection parameters. */
export const TITLE_SIMILARITY_THRESHOLD = 0.85;
const TITLE_MIN_LENGTH = 20;
const TITLE_WINDOW_DAYS = 7;
const TITLE_CANDIDATE_LIMIT = 5000;
/** D1 allows 100 bound parameters per statement. */
const CHUNK = 50;

export interface IngestStats {
  received: number;
  inserted: number;
  updated: number;
  duplicates: { url: number; content: number; title: number };
  invalidItems: number;
  missingDates: number;
}

interface Prepared {
  item: NormalizedItem;
  canonicalUrl: string;
  urlHash: string;
  normalizedTitle: string;
  excerpt: string;
  contentHash: string | null;
  publishedAt: string | null;
  dateConfidence: "source" | "missing";
}

interface Duplicate {
  of: number;
  reason: "url" | "content" | "title";
}

interface TitleCandidate {
  id: number;
  sourceId: number;
  title: string;
}

function chunks<T>(arr: T[], size = CHUNK): T[][] {
  const out: T[][] = [];
  for (let i = 0; i < arr.length; i += size) out.push(arr.slice(i, i + size));
  return out;
}

/** Numbers in a title (versions, years, model sizes) must match for a title duplicate. */
function numberTokens(s: string): string {
  return (normalizeForCompare(s).match(/\d+/g) ?? []).join(" ");
}

export function isTitleDuplicate(a: string, b: string): boolean {
  const na = normalizeForCompare(a);
  const nb = normalizeForCompare(b);
  if (na.length < TITLE_MIN_LENGTH || nb.length < TITLE_MIN_LENGTH) return false;
  if (numberTokens(na) !== numberTokens(nb)) return false;
  return titleSimilarity(na, nb) >= TITLE_SIMILARITY_THRESHOLD;
}

async function prepare(item: NormalizedItem, now: Date): Promise<Prepared> {
  const canonicalUrl = canonicalizeUrl(item.url);
  const text = item.content.trim();
  const date = validatePublishedAt(item.publishedRaw, now);
  return {
    item,
    canonicalUrl,
    urlHash: await sha256Hex(canonicalUrl),
    normalizedTitle: normalizeForCompare(item.title),
    excerpt: truncate(text, EXCERPT_MAX_CHARS),
    contentHash: text.length >= MIN_HASHABLE_CONTENT ? await sha256Hex(normalizeForCompare(text)) : null,
    publishedAt: date.publishedAt,
    dateConfidence: date.confidence,
  };
}

/** Maps hash -> id of the original (non-duplicate) item. */
async function lookupHashes(db: D1Database, column: "url_hash" | "content_hash", hashes: string[]): Promise<Map<string, number>> {
  const map = new Map<string, number>();
  for (const part of chunks([...new Set(hashes)])) {
    const { results } = await db
      .prepare(
        `SELECT ${column} AS h, COALESCE(duplicate_of, id) AS original
         FROM raw_items WHERE ${column} IN (${part.map(() => "?").join(",")}) ORDER BY id`,
      )
      .bind(...part)
      .all<{ h: string; original: number }>();
    for (const r of results) if (!map.has(r.h)) map.set(r.h, r.original);
  }
  return map;
}

/**
 * Stores connector output: refreshes metrics of items already seen from this
 * source, and inserts new items after duplicate detection against everything
 * already stored (exact URL, identical content, or near-identical title from a
 * different source within the last week).
 */
export async function ingestItems(db: D1Database, source: SourceRow, items: NormalizedItem[], now = new Date()): Promise<IngestStats> {
  const stats: IngestStats = { received: items.length, inserted: 0, updated: 0, duplicates: { url: 0, content: 0, title: 0 }, invalidItems: 0, missingDates: 0 };

  // De-duplicate within the batch by external id, dropping unusable items.
  const byExternal = new Map<string, NormalizedItem>();
  for (const it of items) {
    if (!it.externalId || !it.url || !it.title.trim()) {
      stats.invalidItems++;
      continue;
    }
    if (!byExternal.has(it.externalId)) byExternal.set(it.externalId, it);
  }
  const unique = [...byExternal.values()];
  if (!unique.length) return stats;

  // 1. Items this source already produced: refresh metrics only.
  const known = new Set<string>();
  for (const part of chunks(unique.map((i) => i.externalId))) {
    const { results } = await db
      .prepare(`SELECT external_id FROM raw_items WHERE source_id = ? AND external_id IN (${part.map(() => "?").join(",")})`)
      .bind(source.id, ...part)
      .all<{ external_id: string }>();
    for (const r of results) known.add(r.external_id);
  }
  const updates = unique
    .filter((i) => known.has(i.externalId) && i.metrics && Object.keys(i.metrics).length)
    .map((i) =>
      db.prepare("UPDATE raw_items SET metrics_json = ? WHERE source_id = ? AND external_id = ?").bind(JSON.stringify(i.metrics), source.id, i.externalId),
    );
  if (updates.length) {
    await db.batch(updates);
    stats.updated = updates.length;
  }

  // 2. New items: prepare and detect duplicates.
  const fresh = await Promise.all(unique.filter((i) => !known.has(i.externalId)).map((i) => prepare(i, now)));
  if (!fresh.length) return stats;

  const urlMap = await lookupHashes(db, "url_hash", fresh.map((p) => p.urlHash));
  const contentMap = await lookupHashes(db, "content_hash", fresh.flatMap((p) => (p.contentHash ? [p.contentHash] : [])));
  const windowStart = new Date(now.getTime() - TITLE_WINDOW_DAYS * 86400_000).toISOString();
  const { results: recentTitles } = await db
    .prepare(
      `SELECT id, source_id AS sourceId, normalized_title AS title FROM raw_items
       WHERE fetched_at >= ? AND status != 'duplicate' AND source_id != ?
       ORDER BY id DESC LIMIT ?`,
    )
    .bind(windowStart, source.id, TITLE_CANDIDATE_LIMIT)
    .all<TitleCandidate>();

  const fetchedAt = now.toISOString();
  for (const p of fresh) {
    let dup: Duplicate | null = null;
    const byUrl = urlMap.get(p.urlHash);
    if (byUrl !== undefined) dup = { of: byUrl, reason: "url" };
    else if (p.contentHash && contentMap.has(p.contentHash)) dup = { of: contentMap.get(p.contentHash)!, reason: "content" };
    else {
      const match = recentTitles.find((c) => isTitleDuplicate(c.title, p.normalizedTitle));
      if (match) dup = { of: match.id, reason: "title" };
    }

    const row = await db
      .prepare(
        `INSERT INTO raw_items (source_id, external_id, url, canonical_url, url_hash, title, normalized_title, author,
           published_at, published_at_confidence, fetched_at, content_excerpt, content_hash, metrics_json, discussion_url,
           status, duplicate_of, duplicate_reason)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
         ON CONFLICT(source_id, external_id) DO NOTHING
         RETURNING id`,
      )
      .bind(
        source.id, p.item.externalId, p.item.url, p.canonicalUrl, p.urlHash, p.item.title.trim(), p.normalizedTitle,
        p.item.author ?? null, p.publishedAt, p.dateConfidence, fetchedAt, p.excerpt, p.contentHash,
        JSON.stringify(p.item.metrics ?? {}), p.item.discussionUrl ?? null,
        dup ? "duplicate" : "new", dup?.of ?? null, dup?.reason ?? null,
      )
      .first<{ id: number }>();
    if (!row) continue; // concurrent insert of the same item

    if (p.dateConfidence === "missing") stats.missingDates++;
    if (dup) {
      stats.duplicates[dup.reason]++;
      // If the original was already analysed, attach this report to its discovery.
      await db
        .prepare(
          `INSERT OR IGNORE INTO discovery_sources (discovery_id, item_id, role)
           SELECT discovery_id, ?, ? FROM discovery_sources WHERE item_id = ? AND role = 'primary'`,
        )
        .bind(row.id, source.type === "hn" ? "discussion" : "corroborating", dup.of)
        .run();
    } else {
      stats.inserted++;
      // Make later items in this batch dedupe against this one too.
      urlMap.set(p.urlHash, row.id);
      if (p.contentHash) contentMap.set(p.contentHash, row.id);
    }
  }
  return stats;
}
