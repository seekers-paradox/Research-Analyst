import { buildApp } from "./api/routes";
import { startScheduledBriefing } from "./briefing/run";
import { finishJob, pruneJobs, startJob } from "./db/jobs";
import { syncCatalog } from "./db/sources";
import type { Env } from "./env";
import { errorMessage, log } from "./lib/log";
import { handleAnalyzeBatch, scheduleAnalysis, type AnalyzeMessage } from "./pipeline/analysis";
import { enqueueDueSources, handleCollectBatch, type CollectMessage } from "./pipeline/collect";

export { BriefingWorkflow } from "./briefing/run";

const app = buildApp();

/**
 * Cron tick: seed new catalog sources, enqueue sources that are due, queue
 * triage/analysis work within the AI budget, prune old logs.
 */
export async function runScheduledCollection(env: Env, now = new Date()): Promise<string[]> {
  const jobId = await startJob(env.DB, "schedule", null, now);
  try {
    const seeded = await syncCatalog(env.DB);
    const enqueued = await enqueueDueSources(env, now);
    const analysis = await scheduleAnalysis(env, now);
    await pruneJobs(env.DB, 30, now);
    await finishJob(env.DB, jobId, "ok", { seeded, enqueued: enqueued.length, analysis });
    log("info", "tick scheduled", { seeded, enqueued, analysis });
    return enqueued;
  } catch (err) {
    await finishJob(env.DB, jobId, "error", {}, errorMessage(err));
    log("error", "scheduled collection failed", { error: errorMessage(err) });
    throw err;
  }
}

export default {
  fetch: app.fetch,

  async scheduled(controller, env, ctx) {
    if (controller.cron === "*/30 * * * *") {
      ctx.waitUntil(runScheduledCollection(env, new Date(controller.scheduledTime)));
    } else if (controller.cron === "0 15 * * *") {
      ctx.waitUntil(startScheduledBriefing(env, new Date(controller.scheduledTime)));
    } else {
      log("warn", "unknown cron", { cron: controller.cron });
    }
  },

  async queue(batch, env) {
    if (batch.queue === "radar-collect") await handleCollectBatch(batch as MessageBatch<CollectMessage>, env);
    else if (batch.queue === "radar-analyze") await handleAnalyzeBatch(batch as MessageBatch<AnalyzeMessage>, env);
    else log("warn", "unknown queue", { queue: batch.queue });
  },
} satisfies ExportedHandler<Env, CollectMessage | AnalyzeMessage>;
