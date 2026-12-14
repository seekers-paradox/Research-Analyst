import { SOURCE_CATALOG, type CatalogSource } from "../sources/catalog";
import type { SourceRow } from "../sources/types";

export async function getSourceById(db: D1Database, id: number): Promise<SourceRow | null> {
  return db.prepare("SELECT * FROM sources WHERE id = ?").bind(id).first<SourceRow>();
}

export async function getSourceBySlug(db: D1Database, slug: string): Promise<SourceRow | null> {
  return db.prepare("SELECT * FROM sources WHERE slug = ?").bind(slug).first<SourceRow>();
}

export async function listSources(db: D1Database): Promise<SourceRow[]> {
  const { results } = await db.prepare("SELECT * FROM sources ORDER BY category, slug").all<SourceRow>();
  return results;
}

export function insertSourceStatement(db: D1Database, s: CatalogSource, onConflict: "ignore" | "fail") {
  return db
    .prepare(
      `INSERT INTO sources (slug, name, type, url, category, organization, config_json, enabled, poll_interval_min)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)` + (onConflict === "ignore" ? " ON CONFLICT(slug) DO NOTHING" : ""),
    )
    .bind(s.slug, s.name, s.type, s.url, s.category, s.organization, JSON.stringify(s.config ?? {}), s.enabled === false ? 0 : 1, s.pollIntervalMin);
}

/** Inserts catalog sources that don't exist yet. Never modifies existing rows. Returns number inserted. */
export async function syncCatalog(db: D1Database, catalog: CatalogSource[] = SOURCE_CATALOG): Promise<number> {
  if (!catalog.length) return 0;
  const results = await db.batch(catalog.map((s) => insertSourceStatement(db, s, "ignore")));
  return results.reduce((n, r) => n + (r.meta.changes ?? 0), 0);
}

export function isDue(s: SourceRow, now: Date): boolean {
  if (!s.enabled || s.paused_reason) return false;
  if (!s.last_polled_at) return true;
  return now.getTime() - Date.parse(s.last_polled_at) >= s.poll_interval_min * 60_000 - 60_000; // 1 min slack for cron jitter
}

export function parseConfig(s: SourceRow): Record<string, unknown> {
  try {
    const v = JSON.parse(s.config_json);
    return v && typeof v === "object" && !Array.isArray(v) ? v : {};
  } catch {
    return {};
  }
}
