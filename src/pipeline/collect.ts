import { finishJob, startJob } from "../db/jobs";
import { getSourceById, isDue, listSources, parseConfig } from "../db/sources";
import type { Env } from "../env";
import { PermanentError } from "../lib/errors";
import { HttpError } from "../lib/http";
import { errorMessage, log } from "../lib/log";
import { getConnector } from "../sources/registry";
import { ingestItems, type IngestStats } from "./ingest";

export interface CollectMessage {
  sourceId: number;
  reason: "schedule" | "manual";
}

export type CollectOutcome =
  | { status: "skipped"; reason: string }
  | { status: "not_modified" }
  | { status: "ok"; stats: IngestStats; warnings: string[] };

export { PermanentError };

export function classifyError(err: unknown): { permanent: boolean; retryAfterSec?: number } {
  if (err instanceof PermanentError) return { permanent: true };
  if (err instanceof HttpError) {
    // GitHub signals rate limiting with 403 + reset header.
    if (err.status === 403 && err.retryAfterSec !== undefined) return { permanent: false, retryAfterSec: err.retryAfterSec };
    return { permanent: !err.retryable, retryAfterSec: err.retryAfterSec };
  }
  // Parse errors, network glitches etc.: retry (bounded by the queue's max_retries).
  return { permanent: false };
}

/**
 * Enqueues every enabled, un-paused source whose poll interval has elapsed
 * (or the given slugs, if `force`). Marks them polled at enqueue time so the
 * next cron tick does not enqueue them again while they are in flight.
 */
export async function enqueueDueSources(
  env: Env,
  now = new Date(),
  opts: { slugs?: string[]; force?: boolean; reason?: CollectMessage["reason"] } = {},
): Promise<string[]> {
  const all = await listSources(env.DB);
  const selected = all.filter((s) => {
    if (opts.slugs && !opts.slugs.includes(s.slug)) return false;
    if (opts.force) return true;
    return isDue(s, now);
  });
  if (!selected.length) return [];

  const ts = now.toISOString();
  await env.DB.batch(selected.map((s) => env.DB.prepare("UPDATE sources SET last_polled_at = ? WHERE id = ?").bind(ts, s.id)));
  for (let i = 0; i < selected.length; i += 100) {
    await env.COLLECT_QUEUE.sendBatch(selected.slice(i, i + 100).map((s) => ({ body: { sourceId: s.id, reason: opts.reason ?? "schedule" } })));
  }
  return selected.map((s) => s.slug);
}

/** Fetches one source, stores its items and records the outcome. Throws on failure (after recording it). */
export async function collectSource(env: Env, sourceId: number, now = new Date()): Promise<CollectOutcome> {
  const source = await getSourceById(env.DB, sourceId);
  if (!source) return { status: "skipped", reason: "source not found" };
  if (!source.enabled) return { status: "skipped", reason: "disabled" };
  if (source.paused_reason) return { status: "skipped", reason: `paused: ${source.paused_reason}` };

  const jobId = await startJob(env.DB, "collect", source.slug, now);
  try {
    let connector;
    try {
      connector = getConnector(source.type);
    } catch (err) {
      throw new PermanentError(errorMessage(err));
    }
    const result = await connector.fetch(source, parseConfig(source), {
      userAgent: env.USER_AGENT,
      githubToken: env.GITHUB_TOKEN || undefined,
      etag: source.etag,
      lastModified: source.last_modified,
      now,
    });

    const ts = new Date().toISOString();
    if (result.notModified) {
      await env.DB.prepare(
        `UPDATE sources SET last_success_at = ?, last_status = 'not_modified', last_error = NULL, consecutive_failures = 0, updated_at = ? WHERE id = ?`,
      ).bind(ts, ts, source.id).run();
      await finishJob(env.DB, jobId, "ok", { notModified: true });
      return { status: "not_modified" };
    }

    const stats = await ingestItems(env.DB, source, result.items, now);
    const warnings = result.errors ?? [];
    await env.DB.prepare(
      `UPDATE sources SET last_success_at = ?, last_status = 'ok', last_error = ?, last_item_count = ?,
         etag = ?, last_modified = ?, consecutive_failures = 0, updated_at = ? WHERE id = ?`,
    )
      .bind(ts, warnings.length ? warnings.join("; ").slice(0, 1000) : null, result.items.length, result.etag ?? null, result.lastModified ?? null, ts, source.id)
      .run();
    await finishJob(env.DB, jobId, "ok", { ...stats, warnings: warnings.length });
    log("info", "source collected", { source: source.slug, ...stats, warnings });
    return { status: "ok", stats, warnings };
  } catch (err) {
    const msg = errorMessage(err).slice(0, 1000);
    const threshold = Number(env.SOURCE_FAILURE_PAUSE_THRESHOLD) || 8;
    const failures = source.consecutive_failures + 1;
    const pause = failures >= threshold ? `auto-paused after ${failures} consecutive failures` : null;
    const ts = new Date().toISOString();
    await env.DB.prepare(
      `UPDATE sources SET last_status = 'error', last_error = ?, consecutive_failures = ?,
         paused_reason = COALESCE(paused_reason, ?), updated_at = ? WHERE id = ?`,
    ).bind(msg, failures, pause, ts, source.id).run();
    await finishJob(env.DB, jobId, "error", { failures }, msg);
    log(pause ? "error" : "warn", "source collection failed", { source: source.slug, error: msg, failures, paused: !!pause });
    throw err;
  }
}

/** Queue consumer for `radar-collect`. */
export async function handleCollectBatch(batch: MessageBatch<CollectMessage>, env: Env): Promise<void> {
  for (const msg of batch.messages) {
    try {
      await collectSource(env, msg.body.sourceId);
      msg.ack();
    } catch (err) {
      const { permanent, retryAfterSec } = classifyError(err);
      if (permanent) {
        msg.ack(); // failure already recorded on the source; retrying won't help
      } else {
        // Exponential backoff: 2, 4, 8 minutes … unless the server told us how long to wait.
        const delaySeconds = Math.min(retryAfterSec ?? 60 * 2 ** msg.attempts, 12 * 3600);
        msg.retry({ delaySeconds });
      }
    }
  }
}
