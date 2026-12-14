import { callsToday, ModelOutputError, type AiRunner } from "../ai/provider";
import { ANALYSIS_PROMPT_VERSION, analyzeItem } from "../analysis/analyze";
import { fetchArticleText } from "../analysis/article";
import { persistDiscovery, type ItemForPersist, type PersistResult } from "../analysis/persist";
import { prefilter } from "../analysis/prefilter";
import { TRIAGE_PROMPT_VERSION, triageItems, type TriageInput } from "../analysis/triage";
import type { Env } from "../env";
import { errorMessage, log } from "../lib/log";

export type AnalyzeMessage = { kind: "triage"; itemIds: number[] } | { kind: "analyze"; itemId: number };

export const TRIAGE_BATCH_SIZE = 10;
const MAX_TRIAGE_BATCHES_PER_TICK = 5;
const MAX_ANALYSES_PER_TICK = 10;
const MAX_ATTEMPTS = 3;
const STUCK_AFTER_MS = 3 * 3600_000;
/** Below this many characters the feed text is treated as a summary and the article is fetched. */
const SHORT_TEXT_CHARS = 1500;

export interface AnalysisConfig {
  enabled: boolean;
  triageModel: string;
  analysisModel: string;
  triageExtra: Record<string, unknown>;
  analysisExtra: Record<string, unknown>;
  triageDailyLimit: number;
  analysisDailyLimit: number;
  triageMinPriority: number;
  maxAgeDays: number;
}

const int = (v: string | undefined, d: number) => {
  const n = Number(v);
  return Number.isFinite(n) && n >= 0 ? Math.floor(n) : d;
};

export function readAnalysisConfig(env: Env): AnalysisConfig {
  const effort = env.ANALYSIS_REASONING_EFFORT?.trim();
  return {
    enabled: env.ANALYSIS_ENABLED === "true",
    triageModel: env.TRIAGE_MODEL,
    analysisModel: env.ANALYSIS_MODEL,
    // Reasoning is unnecessary for screening; disable it where the model supports that.
    triageExtra: { chat_template_kwargs: { enable_thinking: false } },
    analysisExtra: effort ? { reasoning_effort: effort } : {},
    triageDailyLimit: int(env.TRIAGE_DAILY_LIMIT, 60),
    analysisDailyLimit: int(env.ANALYSIS_DAILY_LIMIT, 40),
    triageMinPriority: int(env.TRIAGE_MIN_PRIORITY, 5),
    maxAgeDays: int(env.ANALYSIS_MAX_AGE_DAYS, 14),
  };
}

interface ItemRow extends ItemForPersist {
  status: string;
  source_slug: string;
  source_name: string;
  source_category: string;
  fetched_at: string;
  analysis_attempts: number;
}

const ITEM_SELECT = `SELECT i.*, s.slug AS source_slug, s.name AS source_name, s.type AS source_type,
  s.category AS source_category, s.organization AS source_organization
  FROM raw_items i JOIN sources s ON s.id = i.source_id`;

function metrics(json: string): Record<string, number> {
  try {
    return JSON.parse(json) ?? {};
  } catch {
    return {};
  }
}

/** Puts items whose queue message was lost (e.g. sent to the DLQ) back into the pipeline, or fails them. */
export async function recoverStuckItems(db: D1Database, now = new Date()): Promise<number> {
  const cutoff = new Date(now.getTime() - STUCK_AFTER_MS).toISOString();
  const res = await db.batch([
    db.prepare(`UPDATE raw_items SET status = 'failed', error = 'gave up after repeated queue failures'
      WHERE status IN ('queued_triage', 'queued_analysis') AND queued_at < ? AND analysis_attempts + 1 >= ?`).bind(cutoff, MAX_ATTEMPTS),
    db.prepare(`UPDATE raw_items SET status = CASE status WHEN 'queued_triage' THEN 'new' ELSE 'triaged_in' END,
      analysis_attempts = analysis_attempts + 1 WHERE status IN ('queued_triage', 'queued_analysis') AND queued_at < ?`).bind(cutoff),
  ]);
  return res.reduce((n, r) => n + (r.meta.changes ?? 0), 0);
}

export interface ScheduleResult {
  skipped?: string;
  recovered: number;
  prefilteredOut: number;
  triageBatches: number;
  analysesQueued: number;
}

/**
 * Called every cron tick. Within the daily budgets: prefilters and queues new
 * items for batched triage, and queues the highest-priority triaged items for
 * deep analysis.
 */
export async function scheduleAnalysis(
  env: Env,
  now = new Date(),
  opts: { force?: boolean; maxTriageBatches?: number; maxAnalyses?: number } = {},
): Promise<ScheduleResult> {
  const cfg = readAnalysisConfig(env);
  const result: ScheduleResult = { recovered: 0, prefilteredOut: 0, triageBatches: 0, analysesQueued: 0 };
  if (!cfg.enabled && !opts.force) return { ...result, skipped: "ANALYSIS_ENABLED is not true" };
  const db = env.DB;
  const ts = now.toISOString();
  result.recovered = await recoverStuckItems(db, now);

  // ── Triage ───────────────────────────────────────────────────────────────
  const triageBudget = Math.max(0, cfg.triageDailyLimit - (await callsToday(db, "triage", now)));
  const batches = Math.min(triageBudget, opts.maxTriageBatches ?? MAX_TRIAGE_BATCHES_PER_TICK);
  if (batches > 0) {
    // Over-fetch so that prefiltered items don't leave batches empty.
    const { results } = await db
      .prepare(`${ITEM_SELECT} WHERE i.status = 'new' ORDER BY COALESCE(i.published_at, i.fetched_at) DESC LIMIT ?`)
      .bind(batches * TRIAGE_BATCH_SIZE * 2)
      .all<ItemRow>();
    const keep: number[] = [];
    const rejected: D1PreparedStatement[] = [];
    for (const it of results) {
      if (keep.length >= batches * TRIAGE_BATCH_SIZE) break;
      const pf = prefilter(
        { title: it.title, content: it.content_excerpt, sourceType: it.source_type, publishedAt: it.published_at, fetchedAt: it.fetched_at, metrics: metrics(it.metrics_json) },
        now,
        cfg.maxAgeDays,
      );
      if (pf.pass) keep.push(it.id);
      else rejected.push(db.prepare("UPDATE raw_items SET status = 'triaged_out', triage_json = ? WHERE id = ?").bind(JSON.stringify({ stage: "prefilter", reason: pf.reason }), it.id));
    }
    if (rejected.length) await db.batch(rejected);
    result.prefilteredOut = rejected.length;

    const groups: number[][] = [];
    for (let i = 0; i < keep.length; i += TRIAGE_BATCH_SIZE) groups.push(keep.slice(i, i + TRIAGE_BATCH_SIZE));
    if (groups.length) {
      await db.batch(keep.map((id) => db.prepare("UPDATE raw_items SET status = 'queued_triage', queued_at = ? WHERE id = ?").bind(ts, id)));
      await env.ANALYZE_QUEUE.sendBatch(groups.map((itemIds) => ({ body: { kind: "triage" as const, itemIds } })));
    }
    result.triageBatches = groups.length;
  }

  // ── Deep analysis ────────────────────────────────────────────────────────
  const analysisBudget = Math.max(0, cfg.analysisDailyLimit - (await callsToday(db, "analysis", now)));
  const n = Math.min(analysisBudget, opts.maxAnalyses ?? MAX_ANALYSES_PER_TICK);
  if (n > 0) {
    const { results } = await db
      .prepare(`SELECT id FROM raw_items WHERE status = 'triaged_in' ORDER BY triage_priority DESC, COALESCE(published_at, fetched_at) DESC LIMIT ?`)
      .bind(n)
      .all<{ id: number }>();
    if (results.length) {
      await db.batch(results.map((r) => db.prepare("UPDATE raw_items SET status = 'queued_analysis', queued_at = ? WHERE id = ?").bind(ts, r.id)));
      await env.ANALYZE_QUEUE.sendBatch(results.map((r) => ({ body: { kind: "analyze" as const, itemId: r.id } })));
    }
    result.analysesQueued = results.length;
  }
  return result;
}

/** Queues specific items straight to deep analysis (admin sample runs). Respects the daily analysis budget. */
export async function queueItemsForAnalysis(env: Env, itemIds: number[], now = new Date()): Promise<{ queued: number[]; rejected: { id: number; reason: string }[] }> {
  const cfg = readAnalysisConfig(env);
  const budget = Math.max(0, cfg.analysisDailyLimit - (await callsToday(env.DB, "analysis", now)));
  const queued: number[] = [];
  const rejected: { id: number; reason: string }[] = [];
  for (const id of itemIds) {
    const row = await env.DB.prepare("SELECT status FROM raw_items WHERE id = ?").bind(id).first<{ status: string }>();
    if (!row) rejected.push({ id, reason: "not found" });
    else if (row.status === "duplicate") rejected.push({ id, reason: "duplicate item; analyse the original" });
    else if (row.status.startsWith("queued_")) rejected.push({ id, reason: "already queued" });
    else if (queued.length >= budget) rejected.push({ id, reason: "daily analysis budget exhausted" });
    else queued.push(id);
  }
  if (queued.length) {
    const ts = now.toISOString();
    await env.DB.batch(queued.map((id) => env.DB.prepare("UPDATE raw_items SET status = 'queued_analysis', queued_at = ? WHERE id = ?").bind(ts, id)));
    await env.ANALYZE_QUEUE.sendBatch(queued.map((itemId) => ({ body: { kind: "analyze" as const, itemId } })));
  }
  return { queued, rejected };
}

/** Marks items for another attempt (or as failed after MAX_ATTEMPTS) after a non-retryable model error. */
async function giveBack(db: D1Database, ids: number[], backTo: "new" | "triaged_in", error: string) {
  await db.batch(
    ids.map((id) =>
      db
        .prepare(
          `UPDATE raw_items SET analysis_attempts = analysis_attempts + 1, error = ?,
             status = CASE WHEN analysis_attempts + 1 >= ? THEN 'failed' ELSE ? END WHERE id = ?`,
        )
        .bind(error.slice(0, 1000), MAX_ATTEMPTS, backTo, id),
    ),
  );
}

export async function runTriage(env: Env, ai: AiRunner, itemIds: number[]): Promise<{ in: number; out: number; missing: number }> {
  const cfg = readAnalysisConfig(env);
  const db = env.DB;
  const { results } = await db
    .prepare(`${ITEM_SELECT} WHERE i.id IN (${itemIds.map(() => "?").join(",")}) AND i.status = 'queued_triage'`)
    .bind(...itemIds)
    .all<ItemRow>();
  if (!results.length) return { in: 0, out: 0, missing: 0 };

  const inputs: TriageInput[] = results.map((r) => ({ id: r.id, source: r.source_name, sourceCategory: r.source_category, title: r.title, excerpt: r.content_excerpt, metrics: metrics(r.metrics_json) }));
  let decisions;
  try {
    decisions = await triageItems(ai, db, cfg.triageModel, inputs, cfg.triageExtra);
  } catch (err) {
    if (err instanceof ModelOutputError) {
      await giveBack(db, results.map((r) => r.id), "new", errorMessage(err));
      return { in: 0, out: 0, missing: results.length };
    }
    throw err;
  }

  const stmts: D1PreparedStatement[] = [];
  const missing: number[] = [];
  let pass = 0;
  for (const r of results) {
    const d = decisions.get(r.id);
    if (!d) {
      missing.push(r.id);
      continue;
    }
    const ok = d.relevant && d.substantive && d.priority >= cfg.triageMinPriority;
    if (ok) pass++;
    stmts.push(
      db
        .prepare("UPDATE raw_items SET status = ?, triage_priority = ?, triage_json = ? WHERE id = ?")
        .bind(ok ? "triaged_in" : "triaged_out", d.priority, JSON.stringify({ stage: "model", model: cfg.triageModel, prompt: TRIAGE_PROMPT_VERSION, ...d }), r.id),
    );
  }
  if (stmts.length) await db.batch(stmts);
  if (missing.length) await giveBack(db, missing, "new", "model returned no decision for this item");
  return { in: pass, out: stmts.length - pass, missing: missing.length };
}

export async function runAnalysis(env: Env, ai: AiRunner, itemId: number): Promise<PersistResult | { skipped: string }> {
  const cfg = readAnalysisConfig(env);
  const db = env.DB;
  const item = await db.prepare(`${ITEM_SELECT} WHERE i.id = ?`).bind(itemId).first<ItemRow>();
  if (!item) return { skipped: "item not found" };
  if (item.status !== "queued_analysis") return { skipped: `status is ${item.status}` };

  // Feeds often carry only a summary: fetch the article (robots.txt permitting).
  let fullText = item.full_text;
  if (!fullText && item.content_excerpt.length < SHORT_TEXT_CHARS && (item.source_type === "rss" || item.source_type === "hn")) {
    fullText = await fetchArticleText(item.url, env.USER_AGENT);
    if (fullText) await db.prepare("UPDATE raw_items SET full_text = ? WHERE id = ?").bind(fullText, item.id).run();
  }
  const text = fullText && fullText.length > item.content_excerpt.length ? fullText : item.content_excerpt;

  let analysis;
  try {
    analysis = await analyzeItem(
      ai,
      db,
      cfg.analysisModel,
      String(item.id),
      {
        title: item.title,
        url: item.url,
        source: item.source_name,
        sourceOrganization: item.source_organization,
        publishedAt: item.published_at,
        metrics: metrics(item.metrics_json),
        text: text || "(no text available beyond the title)",
        summaryOnly: text.length < SHORT_TEXT_CHARS,
      },
      cfg.analysisExtra,
    );
  } catch (err) {
    if (err instanceof ModelOutputError) {
      await giveBack(db, [item.id], "triaged_in", errorMessage(err));
      return { skipped: "invalid model output" };
    }
    throw err;
  }

  if (!analysis.is_substantive) {
    await db
      .prepare("UPDATE raw_items SET status = 'triaged_out', triage_json = ? WHERE id = ?")
      .bind(JSON.stringify({ stage: "analysis", reason: "model found no concrete technical development", confidence_reason: analysis.confidence_reason }), item.id)
      .run();
    return { skipped: "not substantive" };
  }
  const res = await persistDiscovery(db, { ...item, full_text: fullText }, analysis, { model: cfg.analysisModel, promptVersion: ANALYSIS_PROMPT_VERSION });
  log("info", "discovery analysed", { item: item.id, slug: res.slug, composite: res.composite, breakthrough: res.breakthrough, verified: res.verifiedClaims, unverified: res.unverifiedClaims });
  return res;
}

/** Queue consumer for `radar-analyze`. */
export async function handleAnalyzeBatch(batch: MessageBatch<AnalyzeMessage>, env: Env, ai: AiRunner = env.AI as unknown as AiRunner): Promise<void> {
  for (const msg of batch.messages) {
    try {
      if (msg.body.kind === "triage") await runTriage(env, ai, msg.body.itemIds);
      else await runAnalysis(env, ai, msg.body.itemId);
      msg.ack();
    } catch (err) {
      // Model capacity/network errors: retry with backoff. After max_retries the message goes to
      // the DLQ and recoverStuckItems() returns its items to the pipeline.
      log("warn", "analysis message failed", { body: msg.body, attempts: msg.attempts, error: errorMessage(err) });
      msg.retry({ delaySeconds: Math.min(60 * 2 ** msg.attempts, 3600) });
    }
  }
}
