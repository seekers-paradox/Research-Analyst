import type { Analysis } from "./analyze";
import { buildEvidenceIndex, checkClaim, type CheckedClaim } from "./evidence";
import {
  adoptionScore,
  applyNoveltyPenalty,
  compositeScore,
  isBreakthrough,
  LLM_DIMENSIONS,
  type AdoptionSignals,
  type DimensionScore,
} from "./scoring";

export interface ItemForPersist {
  id: number;
  source_id: number;
  source_type: string;
  source_organization: string | null;
  title: string;
  url: string;
  published_at: string | null;
  content_excerpt: string;
  full_text: string | null;
  metrics_json: string;
}

export interface PersistResult {
  discoveryId: number;
  slug: string;
  composite: number;
  breakthrough: boolean;
  verifiedClaims: number;
  unverifiedClaims: number;
}

export function slugify(title: string, id: number): string {
  const base = title
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60)
    .replace(/-+$/g, "");
  return `${base || "discovery"}-${id}`;
}

export function normalizeTag(t: string): string | null {
  const n = t.toLowerCase().replace(/[^a-z0-9+#. -]+/g, " ").replace(/\s+/g, " ").trim();
  return n.length >= 2 && n.length <= 40 ? n : null;
}

/** Runs every evidenced statement through the quote verifier. Unverified key facts are dropped. */
export function checkAllClaims(item: Pick<ItemForPersist, "title" | "content_excerpt" | "full_text">, a: Analysis): { claims: CheckedClaim[]; droppedFacts: number } {
  const index = buildEvidenceIndex(item.title, item.content_excerpt, item.full_text);
  const claims: CheckedClaim[] = [
    checkClaim(index, "what_happened", a.what_happened),
    checkClaim(index, "problem", a.problem),
    checkClaim(index, "previous_limitation", a.previous_limitation),
    checkClaim(index, "new_capability", a.new_capability),
    checkClaim(index, "how_it_works", a.how_it_works),
    ...a.limitations.map((l) => checkClaim(index, "limitation", l)),
  ];
  let droppedFacts = 0;
  for (const f of a.key_facts) {
    const c = checkClaim(index, "key_fact", { text: f.fact, evidence: [f.evidence] });
    if (c.verified) claims.push(c);
    else droppedFacts++; // a "fact" without a verifiable quote is not shown at all
  }
  return { claims, droppedFacts };
}

function metricsOf(json: string): Record<string, number> {
  try {
    const v = JSON.parse(json);
    return v && typeof v === "object" ? v : {};
  } catch {
    return {};
  }
}

/** Stores a discovery and everything attached to it. Re-analysing an item replaces its previous discovery. */
export async function persistDiscovery(
  db: D1Database,
  item: ItemForPersist,
  a: Analysis,
  meta: { model: string; promptVersion: string },
  now = new Date(),
): Promise<PersistResult> {
  const ts = now.toISOString();
  const { claims } = checkAllClaims(item, a);
  const whatVerified = claims.find((c) => c.field === "what_happened")?.verified ?? false;
  const verifiedClaims = claims.filter((c) => c.verified).length;
  const unverifiedClaims = claims.length - verifiedClaims;

  // Other items reporting the same development (duplicates linked during ingestion).
  const { results: related } = await db
    .prepare(
      `SELECT i.id, i.source_id, i.metrics_json, s.type AS source_type FROM raw_items i JOIN sources s ON s.id = i.source_id
       WHERE i.duplicate_of = ?`,
    )
    .bind(item.id)
    .all<{ id: number; source_id: number; metrics_json: string; source_type: string }>();

  const allMetrics = [metricsOf(item.metrics_json), ...related.map((r) => metricsOf(r.metrics_json))];
  const signals: AdoptionSignals = {
    stars: Math.max(0, ...allMetrics.map((m) => m.gh_stars ?? 0)),
    hnPoints: Math.max(0, ...allMetrics.map((m) => m.hn_points ?? 0)),
    hnComments: Math.max(0, ...allMetrics.map((m) => m.hn_comments ?? 0)),
    distinctSources: new Set([item.source_id, ...related.map((r) => r.source_id)]).size,
  };

  const tags = [...new Set(a.tags.map(normalizeTag).filter((t): t is string => !!t))];
  let similarRecent = 0;
  if (tags.length >= 2) {
    const since = new Date(now.getTime() - 30 * 86400_000).toISOString();
    const row = await db
      .prepare(
        `SELECT COUNT(*) AS n FROM (
           SELECT dt.discovery_id FROM discovery_tags dt
           JOIN tags t ON t.id = dt.tag_id JOIN discoveries d ON d.id = dt.discovery_id
           WHERE t.name IN (${tags.map(() => "?").join(",")}) AND d.analyzed_at >= ? AND d.primary_item_id != ?
           GROUP BY dt.discovery_id HAVING COUNT(*) >= 2)`,
      )
      .bind(...tags, since, item.id)
      .first<{ n: number }>();
    similarRecent = row?.n ?? 0;
  }

  const scores: DimensionScore[] = LLM_DIMENSIONS.map((d) => ({ dimension: d, value: a.scores[d].score, rationale: a.scores[d].rationale, method: "llm" as const }));
  const noveltyIdx = scores.findIndex((s) => s.dimension === "novelty");
  scores[noveltyIdx] = applyNoveltyPenalty(scores[noveltyIdx]!, similarRecent);
  scores.push(adoptionScore(signals));
  const composite = compositeScore(scores);
  const breakthrough = isBreakthrough(scores, a.confidence, whatVerified);

  const isCloudflare =
    /cloudflare/i.test(item.source_organization ?? "") ||
    /cloudflare/i.test(a.organization ?? "") ||
    tags.some((t) => t.includes("cloudflare")) ||
    /(^|\.)cloudflare\.com$/i.test(safeHost(item.url));

  // Replace any previous analysis of this item.
  await db.prepare("DELETE FROM discoveries WHERE primary_item_id = ?").bind(item.id).run();

  const slug = slugify(a.title, item.id);
  const inserted = await db
    .prepare(
      `INSERT INTO discoveries (slug, primary_item_id, title, category, organization, published_at, what_happened, simple_explanation,
         problem, previous_limitation, new_capability, how_it_works, why_it_matters, applications_json, limitations_json, learn_next_json,
         confidence, confidence_reason, composite_score, is_breakthrough, is_cloudflare, verified_claims, unverified_claims,
         model, prompt_version, analyzed_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id`,
    )
    .bind(
      slug, item.id, a.title, a.category, a.organization ?? item.source_organization, item.published_at,
      a.what_happened.text, a.simple_explanation, a.problem.text, a.previous_limitation.text, a.new_capability.text,
      a.how_it_works.text, a.why_it_matters, JSON.stringify(a.applications), JSON.stringify(a.limitations.map((l) => l.text)),
      JSON.stringify(a.learn_next), a.confidence, a.confidence_reason, composite, breakthrough ? 1 : 0, isCloudflare ? 1 : 0,
      verifiedClaims, unverifiedClaims, meta.model, meta.promptVersion, ts, ts,
    )
    .first<{ id: number }>();
  const id = inserted!.id;

  const stmts: D1PreparedStatement[] = [
    db.prepare("INSERT INTO discovery_sources (discovery_id, item_id, role) VALUES (?, ?, 'primary')").bind(id, item.id),
    ...related.map((r) =>
      db.prepare("INSERT OR IGNORE INTO discovery_sources (discovery_id, item_id, role) VALUES (?, ?, ?)").bind(id, r.id, r.source_type === "hn" ? "discussion" : "corroborating"),
    ),
    ...claims.map((c) => db.prepare("INSERT INTO claims (discovery_id, field, text, evidence_quote, verified) VALUES (?, ?, ?, ?, ?)").bind(id, c.field, c.text, c.quote, c.verified ? 1 : 0)),
    ...scores.map((s) => db.prepare("INSERT INTO scores (discovery_id, dimension, value, rationale, method) VALUES (?, ?, ?, ?, ?)").bind(id, s.dimension, s.value, s.rationale, s.method)),
    ...tags.flatMap((t) => [
      db.prepare("INSERT INTO tags (name) VALUES (?) ON CONFLICT(name) DO NOTHING").bind(t),
      db.prepare("INSERT OR IGNORE INTO discovery_tags (discovery_id, tag_id) SELECT ?, id FROM tags WHERE name = ?").bind(id, t),
    ]),
    ...a.opportunities.map((o) =>
      db
        .prepare(
          `INSERT INTO opportunities (discovery_id, title, opportunity_type, problem, target_user, solution, technologies_json, mvp_scope, difficulty, limitations, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
        )
        .bind(id, o.title, o.opportunity_type, o.problem, o.target_user, o.solution, JSON.stringify(o.technologies), o.mvp_scope, o.difficulty, o.limitations, ts),
    ),
    db.prepare("UPDATE raw_items SET status = 'analyzed', error = NULL WHERE id = ?").bind(item.id),
  ];
  await db.batch(stmts);

  return { discoveryId: id, slug, composite, breakthrough, verifiedClaims, unverifiedClaims };
}

function safeHost(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return "";
  }
}
