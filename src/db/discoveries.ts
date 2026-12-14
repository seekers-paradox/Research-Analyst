import { z } from "zod";

export const DiscoveryListQuerySchema = z.object({
  category: z.string().max(40).optional(),
  tag: z.string().max(40).optional(),
  breakthrough: z.enum(["true", "false"]).optional(),
  cloudflare: z.enum(["true", "false"]).optional(),
  sourceCategory: z.enum(["ai_labs", "dev_tools", "research", "infrastructure", "emerging"]).optional(),
  /** Comma-separated connector types of the primary source, e.g. "github_search,github_releases". */
  sourceType: z.string().regex(/^[a-z_]+(,[a-z_]+)*$/).max(100).optional(),
  saved: z.enum(["true"]).optional(),
  /** Window end for "since" (exclusive), used for day views. */
  until: z.iso.datetime({ offset: true }).optional(),
  minScore: z.coerce.number().min(0).max(10).optional(),
  since: z.iso.datetime({ offset: true }).optional(),
  sort: z.enum(["score", "recent"]).default("score"),
  limit: z.coerce.number().int().min(1).max(100).default(30),
  offset: z.coerce.number().int().min(0).max(100_000).default(0),
});
export type DiscoveryListQuery = z.infer<typeof DiscoveryListQuerySchema>;

const parseJson = <T>(s: unknown, d: T): T => {
  try {
    return s ? (JSON.parse(String(s)) as T) : d;
  } catch {
    return d;
  }
};

export async function listDiscoveries(db: D1Database, q: DiscoveryListQuery) {
  const where: string[] = [];
  const binds: unknown[] = [];
  if (q.category) (where.push("d.category = ?"), binds.push(q.category));
  if (q.breakthrough) where.push(`d.is_breakthrough = ${q.breakthrough === "true" ? 1 : 0}`);
  if (q.cloudflare) where.push(`d.is_cloudflare = ${q.cloudflare === "true" ? 1 : 0}`);
  if (q.sourceCategory) (where.push("s.category = ?"), binds.push(q.sourceCategory));
  if (q.minScore !== undefined) (where.push("d.composite_score >= ?"), binds.push(q.minScore));
  if (q.since) (where.push("COALESCE(d.published_at, d.analyzed_at) >= ?"), binds.push(new Date(q.since).toISOString()));
  if (q.until) (where.push("COALESCE(d.published_at, d.analyzed_at) < ?"), binds.push(new Date(q.until).toISOString()));
  if (q.sourceType) {
    const types = q.sourceType.split(",");
    where.push(`s.type IN (${types.map(() => "?").join(",")})`);
    binds.push(...types);
  }
  if (q.saved) where.push("b.discovery_id IS NOT NULL");
  if (q.tag) (where.push("EXISTS (SELECT 1 FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = d.id AND t.name = ?)"), binds.push(q.tag.toLowerCase()));
  const order = q.saved
    ? "b.created_at DESC"
    : q.sort === "recent"
      ? "COALESCE(d.published_at, d.analyzed_at) DESC"
      : "d.composite_score DESC, COALESCE(d.published_at, d.analyzed_at) DESC";
  const { results } = await db
    .prepare(
      `SELECT d.id, d.slug, d.title, d.category, d.organization, d.published_at, d.what_happened, d.why_it_matters,
         d.composite_score, d.is_breakthrough, d.is_cloudflare, d.confidence, d.analyzed_at,
         i.url, s.slug AS source, s.name AS source_name, s.type AS source_type, s.category AS source_category,
         b.discovery_id IS NOT NULL AS saved, b.note AS saved_note,
         (SELECT group_concat(t.name, '|') FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = d.id) AS tags
       FROM discoveries d JOIN raw_items i ON i.id = d.primary_item_id JOIN sources s ON s.id = i.source_id
       LEFT JOIN bookmarks b ON b.discovery_id = d.id
       ${where.length ? "WHERE " + where.join(" AND ") : ""}
       ORDER BY ${order} LIMIT ? OFFSET ?`,
    )
    .bind(...binds, q.limit, q.offset)
    .all<Record<string, unknown>>();
  return results.map((r) => ({
    slug: r.slug as string,
    title: r.title as string,
    category: r.category as string,
    organization: (r.organization as string | null) ?? null,
    publishedAt: (r.published_at as string | null) ?? null,
    whatHappened: r.what_happened as string,
    whyItMatters: r.why_it_matters as string,
    score: r.composite_score as number,
    breakthrough: !!r.is_breakthrough,
    cloudflare: !!r.is_cloudflare,
    confidence: r.confidence as "low" | "medium" | "high",
    analyzedAt: r.analyzed_at as string,
    url: r.url as string,
    source: r.source as string,
    sourceName: r.source_name as string,
    sourceType: r.source_type as string,
    sourceCategory: r.source_category,
    saved: !!r.saved,
    savedNote: (r.saved_note as string | null) ?? null,
    tags: r.tags ? String(r.tags).split("|") : [],
  }));
}

export async function getDiscovery(db: D1Database, slug: string) {
  const d = await db.prepare("SELECT * FROM discoveries WHERE slug = ?").bind(slug).first<Record<string, any>>();
  if (!d) return null;
  const [sources, claims, scores, tags, opportunities, bookmark] = await db.batch([
    db.prepare(
      `SELECT ds.role, i.id AS item_id, i.title, i.url, i.discussion_url, i.published_at, i.metrics_json, s.name AS source, s.slug AS source_slug
       FROM discovery_sources ds JOIN raw_items i ON i.id = ds.item_id JOIN sources s ON s.id = i.source_id
       WHERE ds.discovery_id = ? ORDER BY CASE ds.role WHEN 'primary' THEN 0 ELSE 1 END, i.id`,
    ).bind(d.id),
    db.prepare("SELECT field, text, evidence_quote, verified FROM claims WHERE discovery_id = ? ORDER BY id").bind(d.id),
    db.prepare("SELECT dimension, value, rationale, method FROM scores WHERE discovery_id = ?").bind(d.id),
    db.prepare("SELECT t.name FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = ? ORDER BY t.name").bind(d.id),
    db.prepare("SELECT * FROM opportunities WHERE discovery_id = ? ORDER BY id").bind(d.id),
    db.prepare("SELECT note, created_at FROM bookmarks WHERE discovery_id = ?").bind(d.id),
  ]);
  const saved = (bookmark!.results as { note: string | null; created_at: string }[])[0];
  return {
    slug: d.slug,
    title: d.title,
    category: d.category,
    organization: d.organization,
    publishedAt: d.published_at,
    sections: {
      whatHappened: d.what_happened,
      simpleExplanation: d.simple_explanation,
      problem: d.problem,
      previousLimitation: d.previous_limitation,
      newCapability: d.new_capability,
      howItWorks: d.how_it_works,
      whyItMatters: d.why_it_matters,
      applications: parseJson<string[]>(d.applications_json, []),
      limitations: parseJson<string[]>(d.limitations_json, []),
      learnNext: parseJson<string[]>(d.learn_next_json, []),
    },
    score: d.composite_score,
    breakthrough: !!d.is_breakthrough,
    cloudflare: !!d.is_cloudflare,
    confidence: d.confidence,
    confidenceReason: d.confidence_reason,
    verifiedClaims: d.verified_claims,
    unverifiedClaims: d.unverified_claims,
    saved: !!saved,
    savedNote: saved?.note ?? null,
    model: d.model,
    promptVersion: d.prompt_version,
    analyzedAt: d.analyzed_at,
    scores: (scores!.results as Record<string, unknown>[]).map((s) => ({ dimension: s.dimension, value: s.value, rationale: s.rationale, method: s.method })),
    claims: (claims!.results as Record<string, any>[]).map((c) => ({ field: String(c.field), text: String(c.text), quote: (c.evidence_quote as string | null) ?? null, verified: !!c.verified })),
    tags: (tags!.results as { name: string }[]).map((t) => t.name),
    sources: (sources!.results as Record<string, any>[]).map((s) => ({
      role: String(s.role),
      title: String(s.title),
      url: String(s.url),
      discussionUrl: (s.discussion_url as string | null) ?? null,
      publishedAt: (s.published_at as string | null) ?? null,
      source: String(s.source),
      metrics: parseJson(s.metrics_json, {}),
    })),
    opportunities: (opportunities!.results as Record<string, any>[]).map((o) => ({
      title: String(o.title),
      type: String(o.opportunity_type),
      problem: String(o.problem),
      targetUser: String(o.target_user),
      solution: String(o.solution),
      technologies: parseJson<string[]>(o.technologies_json, []),
      mvpScope: String(o.mvp_scope),
      difficulty: o.difficulty as "S" | "M" | "L",
      limitations: String(o.limitations),
    })),
  };
}

export async function aiUsage(db: D1Database, days: number, now = new Date()) {
  const since = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()) - (days - 1) * 86400_000).toISOString();
  const { results } = await db
    .prepare(
      `SELECT substr(created_at, 1, 10) AS day, stage, model, status, COUNT(*) AS calls,
         SUM(COALESCE(input_tokens, 0)) AS input_tokens, SUM(COALESCE(output_tokens, 0)) AS output_tokens,
         CAST(AVG(latency_ms) AS INTEGER) AS avg_latency_ms
       FROM ai_calls WHERE created_at >= ? GROUP BY day, stage, model, status ORDER BY day DESC, stage`,
    )
    .bind(since)
    .all();
  return results;
}

export type DiscoverySummary = Awaited<ReturnType<typeof listDiscoveries>>[number];
export type DiscoveryDetail = NonNullable<Awaited<ReturnType<typeof getDiscovery>>>;

export async function setBookmark(db: D1Database, slug: string, note: string | null): Promise<boolean> {
  const r = await db
    .prepare(
      `INSERT INTO bookmarks (discovery_id, note, created_at) SELECT id, ?, ? FROM discoveries WHERE slug = ?
       ON CONFLICT(discovery_id) DO UPDATE SET note = excluded.note`,
    )
    .bind(note, new Date().toISOString(), slug)
    .run();
  return (r.meta.changes ?? 0) > 0;
}

export async function removeBookmark(db: D1Database, slug: string): Promise<boolean> {
  const r = await db.prepare("DELETE FROM bookmarks WHERE discovery_id = (SELECT id FROM discoveries WHERE slug = ?)").bind(slug).run();
  return (r.meta.changes ?? 0) > 0;
}

export interface OpportunityRow {
  id: number;
  title: string;
  type: string;
  problem: string;
  targetUser: string;
  solution: string;
  technologies: string[];
  mvpScope: string;
  difficulty: "S" | "M" | "L";
  limitations: string;
  discoverySlug: string;
  discoveryTitle: string;
  discoveryScore: number;
}

export async function listOpportunities(db: D1Database, opts: { difficulty?: string; type?: string; limit: number; offset: number }): Promise<OpportunityRow[]> {
  const where = ["1 = 1"];
  const binds: unknown[] = [];
  if (opts.difficulty) (where.push("o.difficulty = ?"), binds.push(opts.difficulty));
  if (opts.type) (where.push("o.opportunity_type = ?"), binds.push(opts.type));
  const { results } = await db
    .prepare(
      `SELECT o.*, d.slug AS d_slug, d.title AS d_title, d.composite_score AS d_score
       FROM opportunities o JOIN discoveries d ON d.id = o.discovery_id
       WHERE ${where.join(" AND ")}
       ORDER BY d.composite_score DESC, o.id DESC LIMIT ? OFFSET ?`,
    )
    .bind(...binds, opts.limit, opts.offset)
    .all<Record<string, any>>();
  return results.map((o) => ({
    id: o.id,
    title: o.title,
    type: o.opportunity_type,
    problem: o.problem,
    targetUser: o.target_user,
    solution: o.solution,
    technologies: parseJson<string[]>(o.technologies_json, []),
    mvpScope: o.mvp_scope,
    difficulty: o.difficulty,
    limitations: o.limitations,
    discoverySlug: o.d_slug,
    discoveryTitle: o.d_title,
    discoveryScore: o.d_score,
  }));
}

export interface TopicSignal {
  tag: string;
  discoveries: number;
  organizations: number;
  sources: number;
  latest: string;
}

/**
 * Raw recurring-topic counts. These are *signals*, not confirmed trends:
 * trend validation (evidence thresholds, momentum) arrives in Phase 6.
 */
export async function topicSignals(db: D1Database, days: number, now = new Date()): Promise<TopicSignal[]> {
  const since = new Date(now.getTime() - days * 86400_000).toISOString();
  const { results } = await db
    .prepare(
      `SELECT t.name AS tag, COUNT(DISTINCT d.id) AS discoveries,
         COUNT(DISTINCT COALESCE(d.organization, s.slug)) AS organizations, COUNT(DISTINCT s.id) AS sources,
         MAX(COALESCE(d.published_at, d.analyzed_at)) AS latest
       FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id JOIN discoveries d ON d.id = dt.discovery_id
       JOIN raw_items i ON i.id = d.primary_item_id JOIN sources s ON s.id = i.source_id
       WHERE COALESCE(d.published_at, d.analyzed_at) >= ?
       GROUP BY t.id HAVING COUNT(DISTINCT d.id) >= 2
       ORDER BY organizations DESC, discoveries DESC LIMIT 30`,
    )
    .bind(since)
    .all<TopicSignal>();
  return results;
}

export interface RadarStats {
  collected24h: number;
  analyzed24h: number;
  discoveries24h: number;
  breakthroughs30d: number;
}

export async function radarStats(db: D1Database, now = new Date()): Promise<RadarStats> {
  const d1 = new Date(now.getTime() - 86400_000).toISOString();
  const d30 = new Date(now.getTime() - 30 * 86400_000).toISOString();
  const row = await db
    .prepare(
      `SELECT
         (SELECT COUNT(*) FROM raw_items WHERE fetched_at >= ?1) AS collected24h,
         (SELECT COUNT(*) FROM discoveries WHERE analyzed_at >= ?1) AS analyzed24h,
         (SELECT COUNT(*) FROM discoveries WHERE COALESCE(published_at, analyzed_at) >= ?1) AS discoveries24h,
         (SELECT COUNT(*) FROM discoveries WHERE is_breakthrough = 1 AND COALESCE(published_at, analyzed_at) >= ?2) AS breakthroughs30d`,
    )
    .bind(d1, d30)
    .first<RadarStats>();
  return row ?? { collected24h: 0, analyzed24h: 0, discoveries24h: 0, breakthroughs30d: 0 };
}
