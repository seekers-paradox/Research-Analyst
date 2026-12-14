import { z } from "zod";

export const DiscoveryListQuerySchema = z.object({
  category: z.string().max(40).optional(),
  tag: z.string().max(40).optional(),
  breakthrough: z.enum(["true", "false"]).optional(),
  cloudflare: z.enum(["true", "false"]).optional(),
  sourceCategory: z.enum(["ai_labs", "dev_tools", "research", "infrastructure", "emerging"]).optional(),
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
  if (q.tag) (where.push("EXISTS (SELECT 1 FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = d.id AND t.name = ?)"), binds.push(q.tag.toLowerCase()));
  const order = q.sort === "recent" ? "COALESCE(d.published_at, d.analyzed_at) DESC" : "d.composite_score DESC, COALESCE(d.published_at, d.analyzed_at) DESC";
  const { results } = await db
    .prepare(
      `SELECT d.id, d.slug, d.title, d.category, d.organization, d.published_at, d.what_happened, d.why_it_matters,
         d.composite_score, d.is_breakthrough, d.is_cloudflare, d.confidence, d.analyzed_at,
         i.url, s.slug AS source, s.category AS source_category,
         (SELECT group_concat(t.name, '|') FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = d.id) AS tags
       FROM discoveries d JOIN raw_items i ON i.id = d.primary_item_id JOIN sources s ON s.id = i.source_id
       ${where.length ? "WHERE " + where.join(" AND ") : ""}
       ORDER BY ${order} LIMIT ? OFFSET ?`,
    )
    .bind(...binds, q.limit, q.offset)
    .all<Record<string, unknown>>();
  return results.map((r) => ({
    slug: r.slug,
    title: r.title,
    category: r.category,
    organization: r.organization,
    publishedAt: r.published_at,
    whatHappened: r.what_happened,
    whyItMatters: r.why_it_matters,
    score: r.composite_score,
    breakthrough: !!r.is_breakthrough,
    cloudflare: !!r.is_cloudflare,
    confidence: r.confidence,
    analyzedAt: r.analyzed_at,
    url: r.url,
    source: r.source,
    sourceCategory: r.source_category,
    tags: r.tags ? String(r.tags).split("|") : [],
  }));
}

export async function getDiscovery(db: D1Database, slug: string) {
  const d = await db.prepare("SELECT * FROM discoveries WHERE slug = ?").bind(slug).first<Record<string, any>>();
  if (!d) return null;
  const [sources, claims, scores, tags, opportunities] = await db.batch([
    db.prepare(
      `SELECT ds.role, i.id AS item_id, i.title, i.url, i.discussion_url, i.published_at, i.metrics_json, s.name AS source, s.slug AS source_slug
       FROM discovery_sources ds JOIN raw_items i ON i.id = ds.item_id JOIN sources s ON s.id = i.source_id
       WHERE ds.discovery_id = ? ORDER BY CASE ds.role WHEN 'primary' THEN 0 ELSE 1 END, i.id`,
    ).bind(d.id),
    db.prepare("SELECT field, text, evidence_quote, verified FROM claims WHERE discovery_id = ? ORDER BY id").bind(d.id),
    db.prepare("SELECT dimension, value, rationale, method FROM scores WHERE discovery_id = ?").bind(d.id),
    db.prepare("SELECT t.name FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = ? ORDER BY t.name").bind(d.id),
    db.prepare("SELECT * FROM opportunities WHERE discovery_id = ? ORDER BY id").bind(d.id),
  ]);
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
    model: d.model,
    promptVersion: d.prompt_version,
    analyzedAt: d.analyzed_at,
    scores: (scores!.results as Record<string, unknown>[]).map((s) => ({ dimension: s.dimension, value: s.value, rationale: s.rationale, method: s.method })),
    claims: (claims!.results as Record<string, unknown>[]).map((c) => ({ field: c.field, text: c.text, quote: c.evidence_quote, verified: !!c.verified })),
    tags: (tags!.results as { name: string }[]).map((t) => t.name),
    sources: (sources!.results as Record<string, unknown>[]).map((s) => ({
      role: s.role,
      title: s.title,
      url: s.url,
      discussionUrl: s.discussion_url,
      publishedAt: s.published_at,
      source: s.source,
      metrics: parseJson(s.metrics_json, {}),
    })),
    opportunities: (opportunities!.results as Record<string, unknown>[]).map((o) => ({
      title: o.title,
      type: o.opportunity_type,
      problem: o.problem,
      targetUser: o.target_user,
      solution: o.solution,
      technologies: parseJson<string[]>(o.technologies_json, []),
      mvpScope: o.mvp_scope,
      difficulty: o.difficulty,
      limitations: o.limitations,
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
