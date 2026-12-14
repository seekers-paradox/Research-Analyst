import { WorkflowEntrypoint, type WorkflowEvent, type WorkflowStep } from "cloudflare:workers";
import type { AiRunner } from "../ai/provider";
import type { Env } from "../env";
import { errorMessage, log } from "../lib/log";
import { readAnalysisConfig } from "../pipeline/analysis";
import { BRIEFING_PROMPT_VERSION, fallbackContent, generateBriefingContent, type BriefingContent } from "./generate";
import { briefingDate, loadCandidates, selectForBriefing } from "./select";
import { loadBriefingSources, recordBriefingFailure, renderBriefingMarkdown, saveBriefing } from "./store";

export interface BriefingParams {
  /** ISO time the 24 h window ends (normally the cron time, 20:30 IST). */
  windowEnd: string;
  regenerate?: boolean;
}

export interface BriefingPlan {
  date: string;
  windowStart: string;
  windowEnd: string;
  ids: number[];
  older: number[];
  skipped: number;
  /** Set when there is nothing to do (a briefing for this date already exists). */
  skip?: string;
}

export interface BriefingResult {
  date: string;
  status: "ready" | "quiet" | "skipped";
  items: number;
  generation?: string;
  reason?: string;
}

function timeZone(env: Env) {
  return env.DISPLAY_TIMEZONE || "Asia/Kolkata";
}

export async function planBriefing(env: Env, params: BriefingParams): Promise<BriefingPlan> {
  const end = new Date(params.windowEnd);
  const date = briefingDate(end, timeZone(env));
  const windowStart = new Date(end.getTime() - 24 * 3600_000).toISOString();
  const base = { date, windowStart, windowEnd: end.toISOString(), ids: [], older: [], skipped: 0 };
  if (!params.regenerate) {
    const existing = await env.DB.prepare("SELECT status FROM briefings WHERE date = ?").bind(date).first<{ status: string }>();
    if (existing && (existing.status === "ready" || existing.status === "quiet")) return { ...base, skip: `briefing for ${date} already ${existing.status}` };
  }
  const minScore = Number(env.BRIEFING_MIN_SCORE) || 6;
  const sel = selectForBriefing(await loadCandidates(env.DB, end, date, minScore), end);
  return { ...base, ids: sel.ids, older: sel.older, skipped: sel.skipped.length };
}

export async function generateForPlan(env: Env, ai: AiRunner, plan: BriefingPlan): Promise<BriefingContent> {
  const sources = await loadBriefingSources(env.DB, plan.ids);
  const cfg = readAnalysisConfig(env);
  return generateBriefingContent(ai, env.DB, cfg.analysisModel, plan.date, sources, cfg.analysisExtra);
}

/** When the model can't be reached at all, the briefing is still published from stored analyses. */
async function fallbackForPlan(env: Env, plan: BriefingPlan, err: unknown): Promise<BriefingContent> {
  log("error", "briefing model unavailable, using stored analyses", { date: plan.date, error: errorMessage(err) });
  return fallbackContent(await loadBriefingSources(env.DB, plan.ids), `model unavailable: ${errorMessage(err)}`);
}

export async function persistPlan(env: Env, plan: BriefingPlan, content: BriefingContent): Promise<BriefingResult> {
  const sources = await loadBriefingSources(env.DB, plan.ids);
  const markdown = renderBriefingMarkdown({ date: plan.date, sources, content, older: plan.older, baseUrl: env.PUBLIC_BASE_URL });
  const usedModel = sources.length && content.generation === "model";
  await saveBriefing(env.DB, {
    date: plan.date,
    windowStart: plan.windowStart,
    windowEnd: plan.windowEnd,
    sources,
    content,
    older: plan.older,
    markdown,
    model: usedModel ? readAnalysisConfig(env).analysisModel : null,
    promptVersion: usedModel ? BRIEFING_PROMPT_VERSION : null,
  });
  log("info", "briefing saved", { date: plan.date, items: sources.length, generation: content.generation });
  return { date: plan.date, status: sources.length ? "ready" : "quiet", items: sources.length, generation: sources.length ? content.generation : "none" };
}

/** Runs the whole briefing in one go (admin endpoint, tests). The cron uses BriefingWorkflow instead. */
export async function runBriefing(env: Env, ai: AiRunner, params: BriefingParams): Promise<BriefingResult> {
  const plan = await planBriefing(env, params);
  if (plan.skip) return { date: plan.date, status: "skipped", items: 0, reason: plan.skip };
  try {
    let content: BriefingContent;
    try {
      content = await generateForPlan(env, ai, plan);
    } catch (err) {
      content = await fallbackForPlan(env, plan, err);
    }
    return await persistPlan(env, plan, content);
  } catch (err) {
    await recordBriefingFailure(env.DB, plan.date, plan.windowStart, plan.windowEnd, errorMessage(err));
    throw err;
  }
}

/**
 * Durable version: each step is retried independently and its result is
 * persisted, so a failure while saving doesn't repeat the model call.
 * (Phase 5 adds a notify step after persist.)
 */
export async function runBriefingSteps(env: Env, ai: AiRunner, params: BriefingParams, step: WorkflowStep): Promise<BriefingResult> {
  const plan = await step.do("select", async () => planBriefing(env, params));
  if (plan.skip) return { date: plan.date, status: "skipped", items: 0, reason: plan.skip };
  try {
    let content: BriefingContent;
    try {
      content = await step.do("generate", { retries: { limit: 3, delay: "2 minutes", backoff: "exponential" }, timeout: "10 minutes" }, async () =>
        JSON.parse(JSON.stringify(await generateForPlan(env, ai, plan))) as BriefingContent,
      );
    } catch (err) {
      content = await step.do("generate-fallback", async () => JSON.parse(JSON.stringify(await fallbackForPlan(env, plan, err))) as BriefingContent);
    }
    return await step.do("persist", { retries: { limit: 3, delay: "30 seconds", backoff: "exponential" } }, async () => persistPlan(env, plan, content));
  } catch (err) {
    await step.do("record-failure", async () => {
      await recordBriefingFailure(env.DB, plan.date, plan.windowStart, plan.windowEnd, errorMessage(err));
      return { recorded: true };
    });
    throw err;
  }
}

export class BriefingWorkflow extends WorkflowEntrypoint<Env, BriefingParams> {
  override async run(event: Readonly<WorkflowEvent<BriefingParams>>, step: WorkflowStep): Promise<BriefingResult> {
    return runBriefingSteps(this.env, this.env.AI as unknown as AiRunner, event.payload, step);
  }
}

/** Cron entry: one workflow instance per briefing date (the instance id makes it idempotent). */
export async function startScheduledBriefing(env: Env, scheduledTime: Date): Promise<string> {
  const date = briefingDate(scheduledTime, timeZone(env));
  const id = `briefing-${date}`;
  try {
    await env.BRIEFING_WORKFLOW.create({ id, params: { windowEnd: scheduledTime.toISOString() } });
    log("info", "briefing workflow started", { id });
  } catch (err) {
    // An instance with this id already exists: the briefing for today was already started.
    log("warn", "briefing workflow not started", { id, error: errorMessage(err) });
  }
  return id;
}
