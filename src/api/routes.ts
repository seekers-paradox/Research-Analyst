import { Hono, type Context } from "hono";
import { z } from "zod";
import { getSourceBySlug, insertSourceStatement, listSources, syncCatalog } from "../db/sources";
import type { Env } from "../env";
import { errorMessage, log } from "../lib/log";
import { isHttpUrl } from "../lib/url";
import { aiUsage, DiscoveryListQuerySchema, getDiscovery, listDiscoveries } from "../db/discoveries";
import { queueItemsForAnalysis, readAnalysisConfig, scheduleAnalysis } from "../pipeline/analysis";
import { enqueueDueSources } from "../pipeline/collect";
import { htmlNotFound, registerWebRoutes } from "../web/routes";
import { runBriefing } from "../briefing/run";
import { getBriefing, listBriefings } from "../briefing/store";
import type { AiRunner } from "../ai/provider";
import { SOURCE_CATEGORIES, SOURCE_TYPES, type SourceRow } from "../sources/types";

type AppEnv = { Bindings: Env };

class ValidationError extends Error {
  constructor(readonly issues: z.core.$ZodIssue[]) {
    super("validation failed");
  }
}

function parse<T extends z.ZodType>(schema: T, input: unknown): z.infer<T> {
  const r = schema.safeParse(input);
  if (!r.success) throw new ValidationError(r.error.issues);
  return r.data;
}

async function jsonBody(c: Context): Promise<unknown> {
  try {
    return await c.req.json();
  } catch {
    throw new ValidationError([{ code: "custom", message: "body must be valid JSON", path: [], input: undefined } as z.core.$ZodIssue]);
  }
}

/** Constant-time string comparison for the admin token. */
function safeEqual(a: string, b: string): boolean {
  const ea = new TextEncoder().encode(a);
  const eb = new TextEncoder().encode(b);
  let diff = ea.length ^ eb.length;
  for (let i = 0; i < Math.max(ea.length, eb.length); i++) diff |= (ea[i] ?? 0) ^ (eb[i] ?? 0);
  return diff === 0;
}

function publicSource(s: SourceRow) {
  return {
    slug: s.slug,
    name: s.name,
    type: s.type,
    url: s.url,
    category: s.category,
    organization: s.organization,
    config: JSON.parse(s.config_json || "{}"),
    enabled: !!s.enabled,
    pollIntervalMin: s.poll_interval_min,
    lastPolledAt: s.last_polled_at,
    lastSuccessAt: s.last_success_at,
    lastStatus: s.last_status,
    lastError: s.last_error,
    lastItemCount: s.last_item_count,
    consecutiveFailures: s.consecutive_failures,
    pausedReason: s.paused_reason,
  };
}

const slugSchema = z.string().regex(/^[a-z0-9][a-z0-9-]{1,62}$/, "lower-case letters, digits and dashes");
const urlSchema = z.string().max(2000).refine(isHttpUrl, "must be an http(s) URL");

const CreateSourceSchema = z.object({
  slug: slugSchema,
  name: z.string().min(1).max(200),
  type: z.enum(SOURCE_TYPES),
  url: urlSchema,
  category: z.enum(SOURCE_CATEGORIES),
  organization: z.string().max(200).nullable().default(null),
  pollIntervalMin: z.number().int().min(15).max(10080).default(180),
  config: z.record(z.string(), z.unknown()).default({}),
  enabled: z.boolean().default(true),
});

const UpdateSourceSchema = z
  .object({
    name: z.string().min(1).max(200),
    url: urlSchema,
    category: z.enum(SOURCE_CATEGORIES),
    organization: z.string().max(200).nullable(),
    pollIntervalMin: z.number().int().min(15).max(10080),
    config: z.record(z.string(), z.unknown()),
    enabled: z.boolean(),
    /** Clears an auto-pause and the failure counter. */
    resume: z.literal(true),
  })
  .partial()
  .strict();

const CollectSchema = z.object({ slugs: z.array(slugSchema).max(100).optional(), force: z.boolean().default(false) }).strict();

const BriefingRunSchema = z
  .object({
    /** End of the 24 h window (ISO). The briefing date is its calendar date in DISPLAY_TIMEZONE. */
    windowEnd: z.iso.datetime({ offset: true }).optional(),
    regenerate: z.boolean().optional(),
  })
  .strict();

const AnalyzeSchema = z
  .object({
    /** Analyse these items directly (skips triage). */
    itemIds: z.array(z.number().int().positive()).min(1).max(25).optional(),
    /** Or run one scheduling pass (prefilter → triage → analysis) even if ANALYSIS_ENABLED is false. */
    maxTriageBatches: z.number().int().min(0).max(10).optional(),
    maxAnalyses: z.number().int().min(0).max(25).optional(),
  })
  .strict();

const ItemsQuerySchema = z.object({
  status: z.enum(["new", "duplicate", "queued_triage", "triaged_out", "triaged_in", "queued_analysis", "analyzed", "failed"]).optional(),
  source: slugSchema.optional(),
  since: z.iso.datetime({ offset: true }).optional(),
  limit: z.coerce.number().int().min(1).max(200).default(50),
  offset: z.coerce.number().int().min(0).max(100_000).default(0),
});

export function buildApp() {
  const app = new Hono<AppEnv>();

  app.onError((err, c) => {
    if (err instanceof ValidationError) return c.json({ error: "invalid_request", issues: err.issues.map((i) => ({ path: i.path.join("."), message: i.message })) }, 400);
    log("error", "unhandled request error", { path: c.req.path, error: errorMessage(err) });
    return c.json({ error: "internal_error" }, 500);
  });
  app.notFound((c) => (c.req.path.startsWith("/api/") || c.req.path === "/health" ? c.json({ error: "not_found" }, 404) : htmlNotFound(c)));

  // Dashboard pages, static assets, security headers and bookmark API.
  registerWebRoutes(app);

  // ── Health ────────────────────────────────────────────────────────────────
  app.get("/health", async (c) => {
    const db = c.env.DB;
    const [sources, lastSchedule, recentErrors, counts] = await Promise.all([
      listSources(db),
      db.prepare("SELECT started_at, finished_at, status, stats_json, error FROM job_runs WHERE kind = 'schedule' ORDER BY id DESC LIMIT 1").first(),
      db.prepare("SELECT subject, started_at, error FROM job_runs WHERE status = 'error' ORDER BY id DESC LIMIT 10").all(),
      db.prepare("SELECT status, COUNT(*) AS n FROM raw_items GROUP BY status").all<{ status: string; n: number }>(),
    ]);
    const enabled = sources.filter((s) => s.enabled);
    const paused = sources.filter((s) => s.paused_reason);
    const failing = sources.filter((s) => s.last_status === "error" && !s.paused_reason);
    const neverSucceeded = enabled.filter((s) => !s.last_success_at && s.last_polled_at);
    const scheduleAgeMin = lastSchedule ? (Date.now() - Date.parse(String(lastSchedule.started_at))) / 60_000 : null;
    // Degraded if the cron hasn't run for over an hour, or sources are paused/failing.
    const status = scheduleAgeMin === null || scheduleAgeMin > 65 ? "stale" : paused.length || failing.length ? "degraded" : "ok";
    return c.json({
      status,
      time: new Date().toISOString(),
      sources: {
        total: sources.length,
        enabled: enabled.length,
        paused: paused.map((s) => ({ slug: s.slug, reason: s.paused_reason, lastError: s.last_error })),
        failing: failing.map((s) => ({ slug: s.slug, failures: s.consecutive_failures, lastError: s.last_error })),
        neverSucceeded: neverSucceeded.map((s) => s.slug),
      },
      items: Object.fromEntries(counts.results.map((r) => [r.status, r.n])),
      lastSchedule,
      recentErrors: recentErrors.results,
    });
  });

  // ── Read API ──────────────────────────────────────────────────────────────
  app.get("/api/sources", async (c) => c.json({ sources: (await listSources(c.env.DB)).map(publicSource) }));

  app.get("/api/items", async (c) => {
    const q = parse(ItemsQuerySchema, c.req.query());
    const where: string[] = [];
    const binds: unknown[] = [];
    if (q.status) (where.push("i.status = ?"), binds.push(q.status));
    if (q.source) (where.push("s.slug = ?"), binds.push(q.source));
    if (q.since) (where.push("i.fetched_at >= ?"), binds.push(new Date(q.since).toISOString()));
    const sql = `SELECT i.id, s.slug AS source, i.title, i.url, i.author, i.published_at AS publishedAt,
        i.published_at_confidence AS publishedAtConfidence, i.fetched_at AS fetchedAt, i.status,
        i.duplicate_of AS duplicateOf, i.duplicate_reason AS duplicateReason, i.discussion_url AS discussionUrl,
        i.metrics_json AS metrics, substr(i.content_excerpt, 1, 400) AS excerpt,
        i.triage_priority AS triagePriority, i.triage_json AS triage, i.error
      FROM raw_items i JOIN sources s ON s.id = i.source_id
      ${where.length ? "WHERE " + where.join(" AND ") : ""}
      ORDER BY i.id DESC LIMIT ? OFFSET ?`;
    const { results } = await c.env.DB.prepare(sql).bind(...binds, q.limit, q.offset).all<Record<string, unknown>>();
    return c.json({ items: results.map((r) => ({ ...r, metrics: JSON.parse(String(r.metrics || "{}")), triage: r.triage ? JSON.parse(String(r.triage)) : null })) });
  });

  app.get("/api/discoveries", async (c) => {
    const q = parse(DiscoveryListQuerySchema, c.req.query());
    return c.json({ discoveries: await listDiscoveries(c.env.DB, q) });
  });

  app.get("/api/discoveries/:slug", async (c) => {
    const slug = parse(z.string().min(1).max(120), c.req.param("slug"));
    const d = await getDiscovery(c.env.DB, slug);
    return d ? c.json({ discovery: d }) : c.json({ error: "not_found" }, 404);
  });

  app.get("/api/ai/usage", async (c) => {
    const days = parse(z.coerce.number().int().min(1).max(31).default(7), c.req.query("days"));
    const cfg = readAnalysisConfig(c.env);
    return c.json({
      config: { enabled: cfg.enabled, triageModel: cfg.triageModel, analysisModel: cfg.analysisModel, triageDailyLimit: cfg.triageDailyLimit, analysisDailyLimit: cfg.analysisDailyLimit },
      usage: await aiUsage(c.env.DB, days),
    });
  });

  app.get("/api/briefings", async (c) => {
    const q = parse(z.object({ limit: z.coerce.number().int().min(1).max(100).default(30), offset: z.coerce.number().int().min(0).default(0) }), c.req.query());
    return c.json({ briefings: await listBriefings(c.env.DB, q.limit, q.offset) });
  });

  app.get("/api/briefings/:date", async (c) => {
    const date = c.req.param("date");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return c.json({ error: "invalid_request", message: "date must be YYYY-MM-DD" }, 400);
    const b = await getBriefing(c.env.DB, date);
    return b ? c.json({ briefing: b }) : c.json({ error: "not_found" }, 404);
  });

  app.get("/api/runs", async (c) => {
    const limit = parse(z.coerce.number().int().min(1).max(200).default(50), c.req.query("limit"));
    const { results } = await c.env.DB.prepare("SELECT * FROM job_runs ORDER BY id DESC LIMIT ?").bind(limit).all();
    return c.json({ runs: results });
  });

  // ── Admin API (bearer token) ──────────────────────────────────────────────
  app.use("/api/admin/*", async (c, next) => {
    const expected = c.env.ADMIN_TOKEN;
    if (!expected) return c.json({ error: "admin_disabled", message: "ADMIN_TOKEN secret is not configured" }, 503);
    const header = c.req.header("authorization") ?? "";
    const token = header.startsWith("Bearer ") ? header.slice(7) : "";
    if (!token || !safeEqual(token, expected)) return c.json({ error: "unauthorized" }, 401);
    await next();
  });

  app.post("/api/admin/sources", async (c) => {
    const b = parse(CreateSourceSchema, await jsonBody(c));
    if (await getSourceBySlug(c.env.DB, b.slug)) return c.json({ error: "conflict", message: `source "${b.slug}" exists` }, 409);
    await insertSourceStatement(c.env.DB, { ...b, pollIntervalMin: b.pollIntervalMin }, "fail").run();
    return c.json({ source: publicSource((await getSourceBySlug(c.env.DB, b.slug))!) }, 201);
  });

  app.patch("/api/admin/sources/:slug", async (c) => {
    const slug = parse(slugSchema, c.req.param("slug"));
    const b = parse(UpdateSourceSchema, await jsonBody(c));
    const existing = await getSourceBySlug(c.env.DB, slug);
    if (!existing) return c.json({ error: "not_found" }, 404);
    const sets: string[] = [];
    const binds: unknown[] = [];
    const set = (col: string, v: unknown) => (sets.push(`${col} = ?`), binds.push(v));
    if (b.name !== undefined) set("name", b.name);
    if (b.url !== undefined) (set("url", b.url), set("etag", null), set("last_modified", null));
    if (b.category !== undefined) set("category", b.category);
    if (b.organization !== undefined) set("organization", b.organization);
    if (b.pollIntervalMin !== undefined) set("poll_interval_min", b.pollIntervalMin);
    if (b.config !== undefined) set("config_json", JSON.stringify(b.config));
    if (b.enabled !== undefined) set("enabled", b.enabled ? 1 : 0);
    if (b.resume) (set("paused_reason", null), set("consecutive_failures", 0));
    if (!sets.length) return c.json({ error: "invalid_request", message: "no fields to update" }, 400);
    set("updated_at", new Date().toISOString());
    await c.env.DB.prepare(`UPDATE sources SET ${sets.join(", ")} WHERE id = ?`).bind(...binds, existing.id).run();
    return c.json({ source: publicSource((await getSourceBySlug(c.env.DB, slug))!) });
  });

  app.post("/api/admin/analyze", async (c) => {
    const b = parse(AnalyzeSchema, await jsonBody(c));
    if (b.itemIds) return c.json(await queueItemsForAnalysis(c.env, b.itemIds), 202);
    const result = await scheduleAnalysis(c.env, new Date(), { force: true, maxTriageBatches: b.maxTriageBatches ?? 1, maxAnalyses: b.maxAnalyses ?? 0 });
    return c.json(result, 202);
  });

  // Runs the briefing synchronously (no Workflow). windowEnd defaults to now;
  // regenerate replaces an existing ready/quiet briefing for that date.
  app.post("/api/admin/briefing", async (c) => {
    const b = parse(BriefingRunSchema, await jsonBody(c));
    const result = await runBriefing(c.env, c.env.AI as unknown as AiRunner, { windowEnd: b.windowEnd ?? new Date().toISOString(), regenerate: b.regenerate });
    return c.json(result);
  });

  app.post("/api/admin/catalog/sync", async (c) => c.json({ inserted: await syncCatalog(c.env.DB) }));

  app.post("/api/admin/collect", async (c) => {
    const b = parse(CollectSchema, await jsonBody(c));
    const enqueued = await enqueueDueSources(c.env, new Date(), { slugs: b.slugs, force: b.force, reason: "manual" });
    return c.json({ enqueued }, 202);
  });

  return app;
}
