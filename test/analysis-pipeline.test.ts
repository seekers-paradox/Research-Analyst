import { env } from "cloudflare:test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { buildApp } from "../src/api/routes";
import type { Env } from "../src/env";
import {
  handleAnalyzeBatch,
  queueItemsForAnalysis,
  recoverStuckItems,
  runAnalysis,
  runTriage,
  scheduleAnalysis,
  type AnalyzeMessage,
} from "../src/pipeline/analysis";
import { ingestItems } from "../src/pipeline/ingest";
import type { NormalizedItem } from "../src/sources/types";
import { fakeAi, sampleAnalysis, SOURCE_TEXT } from "./fixtures/ai";
import { createSource, mockFetch } from "./helpers";

const NOW = new Date("2026-12-14T12:00:00Z");

function makeEnv(over: Partial<Env> = {}) {
  const sent: AnalyzeMessage[] = [];
  const e = {
    ...env,
    ANALYSIS_ENABLED: "true",
    ANALYZE_QUEUE: { send: async () => {}, sendBatch: async (m: { body: AnalyzeMessage }[]) => void sent.push(...m.map((x) => x.body)) },
    ...over,
  } as unknown as Env;
  return { env: e, sent };
}

// Unique text per item: identical bodies would (correctly) be deduplicated by content hash.
const item = (over: Partial<NormalizedItem> = {}): NormalizedItem => ({
  externalId: crypto.randomUUID(),
  url: `https://news.example.com/${crypto.randomUUID()}`,
  title: `Launch ${crypto.randomUUID()}`,
  publishedRaw: "2026-12-14T08:00:00Z",
  content: `${SOURCE_TEXT} Reference ${crypto.randomUUID()}.`,
  ...over,
});

async function status(id: number) {
  return env.DB.prepare("SELECT status, triage_priority, analysis_attempts, error, triage_json FROM raw_items WHERE id = ?").bind(id).first<any>();
}
async function idOf(externalId: string) {
  return (await env.DB.prepare("SELECT id FROM raw_items WHERE external_id = ?").bind(externalId).first<{ id: number }>())!.id;
}

let restoreFetch: () => void;
afterEach(() => restoreFetch());

beforeEach(async () => {
  // No network in tests: article fetches get a 404 and analysis proceeds on the excerpt.
  restoreFetch = mockFetch({ "https://": () => new Response("not found", { status: 404 }) }).restore;
  // Each test starts with an empty pipeline and AI budget.
  await env.DB.batch([env.DB.prepare("UPDATE raw_items SET status = 'triaged_out' WHERE status != 'duplicate'"), env.DB.prepare("DELETE FROM ai_calls")]);
});

describe("scheduleAnalysis", () => {
  it("does nothing (and spends nothing) unless ANALYSIS_ENABLED is true", async () => {
    const { env: e, sent } = makeEnv({ ANALYSIS_ENABLED: "false" });
    const s = await createSource();
    await ingestItems(env.DB, s, [item()], NOW);
    expect(await scheduleAnalysis(e, NOW)).toMatchObject({ skipped: expect.any(String) });
    expect(sent).toEqual([]);
  });

  it("prefilters, then queues triage batches of 10 newest-first", async () => {
    const { env: e, sent } = makeEnv();
    const s = await createSource();
    const items = Array.from({ length: 12 }, (_, i) => item({ externalId: `n${i}`, publishedRaw: `2026-12-14T0${i % 10}:00:00Z` }));
    items.push(item({ externalId: "old", publishedRaw: "2026-01-01T00:00:00Z" }));
    await ingestItems(env.DB, s, items, NOW);
    const r = await scheduleAnalysis(e, NOW);
    expect(r).toMatchObject({ prefilteredOut: 1, triageBatches: 2, analysesQueued: 0 });
    expect(sent.map((m) => (m.kind === "triage" ? m.itemIds.length : 0))).toEqual([10, 2]);
    expect((await status(await idOf("old"))).status).toBe("triaged_out");
    expect((await status(await idOf("n0"))).status).toBe("queued_triage");
  });

  it("respects daily budgets", async () => {
    const { env: e, sent } = makeEnv({ TRIAGE_DAILY_LIMIT: "0", ANALYSIS_DAILY_LIMIT: "1" });
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "b1" }), item({ externalId: "b2" }), item({ externalId: "b3" })], NOW);
    await env.DB.prepare("UPDATE raw_items SET status = 'triaged_in', triage_priority = 6 WHERE external_id IN ('b1','b2','b3')").run();
    await env.DB.prepare("UPDATE raw_items SET triage_priority = 9 WHERE external_id = 'b1'").run();

    // Budget 1: only the highest-priority item is queued, and no triage (limit 0).
    expect(await scheduleAnalysis(e, NOW)).toMatchObject({ triageBatches: 0, analysesQueued: 1 });
    expect(sent).toEqual([{ kind: "analyze", itemId: await idOf("b1") }]);
    expect(await queueItemsForAnalysis(e, [await idOf("b1")], NOW)).toMatchObject({ rejected: [{ reason: "already queued" }] });

    // Once a call is recorded today, the budget is spent.
    await env.DB.prepare("INSERT INTO ai_calls (stage, model, status, created_at) VALUES ('analysis', 'm', 'ok', ?)").bind(NOW.toISOString()).run();
    expect(await queueItemsForAnalysis(e, [await idOf("b2")], NOW)).toMatchObject({ queued: [], rejected: [{ reason: "daily analysis budget exhausted" }] });
    expect(await scheduleAnalysis(e, NOW)).toMatchObject({ analysesQueued: 0 });
  });
});

describe("runTriage", () => {
  it("applies decisions, threshold and returns missing items to the queue", async () => {
    const { env: e } = makeEnv();
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "t1" }), item({ externalId: "t2" }), item({ externalId: "t3" })], NOW);
    const [a, b, c] = [await idOf("t1"), await idOf("t2"), await idOf("t3")];
    await env.DB.prepare(`UPDATE raw_items SET status = 'queued_triage' WHERE id IN (${a},${b},${c})`).run();
    const { ai, calls } = fakeAi(() => ({
      decisions: [
        { id: a, relevant: true, substantive: true, priority: 8, reason: "new capability" },
        { id: b, relevant: true, substantive: true, priority: 3, reason: "minor" },
        { id: 999999, relevant: true, substantive: true, priority: 10, reason: "hallucinated id" },
      ],
    }));
    expect(await runTriage(e, ai, [a, b, c])).toEqual({ in: 1, out: 1, missing: 1 });
    expect(calls[0]!.model).toBe(env.TRIAGE_MODEL);
    expect(calls[0]!.inputs.chat_template_kwargs).toEqual({ enable_thinking: false });
    expect(await status(a)).toMatchObject({ status: "triaged_in", triage_priority: 8 });
    expect(await status(b)).toMatchObject({ status: "triaged_out" });
    expect(await status(c)).toMatchObject({ status: "new", analysis_attempts: 1 });
  });
});

describe("runAnalysis", () => {
  it("persists a discovery with verified claims, scores, tags, sources and opportunities", async () => {
    const { env: e } = makeEnv();
    const blog = await createSource({ organization: "Example Cloud" });
    const hn = await createSource({ type: "hn" });
    await ingestItems(env.DB, blog, [item({ externalId: "main", url: "https://news.example.com/sandboxes" })], NOW);
    await ingestItems(env.DB, hn, [item({ externalId: "hn:1", url: "https://news.example.com/sandboxes", metrics: { hn_points: 300, hn_comments: 120 }, discussionUrl: "https://news.ycombinator.com/item?id=1" })], NOW);
    const id = await idOf("main");
    await env.DB.prepare("UPDATE raw_items SET status = 'queued_analysis' WHERE id = ?").bind(id).run();

    const { ai, calls } = fakeAi(() => sampleAnalysis());
    const res: any = await runAnalysis(e, ai, id);
    expect(calls[0]!.model).toBe(env.ANALYSIS_MODEL);
    expect(calls[0]!.inputs.messages[1].content).toContain("SOURCE TEXT");
    expect(res).toMatchObject({ verifiedClaims: 7, unverifiedClaims: 1, breakthrough: true });
    expect((await status(id)).status).toBe("analyzed");

    const app = buildApp();
    const detail = await (await app.request(`https://r.test/api/discoveries/${res.slug}`, {}, e)).json<any>();
    const d = detail.discovery;
    expect(d.publishedAt).toBe("2026-12-14T08:00:00.000Z"); // from the source, not the model
    expect(d.scores.map((s: any) => s.dimension).sort()).toEqual(["adoption", "emerging_relevance", "novelty", "potential_impact", "practical_usefulness", "technical_significance"]);
    expect(d.scores.find((s: any) => s.dimension === "adoption")).toMatchObject({ method: "computed", rationale: expect.stringContaining("300 HN points") });
    expect(d.claims.some((c: any) => c.text.includes("500 concurrent"))).toBe(false); // fabricated fact dropped
    expect(d.sources.map((s: any) => s.role)).toEqual(["primary", "discussion"]);
    expect(d.tags).toEqual(["ai agents", "sandboxing", "tool calling"]);
    expect(d.opportunities[0]).toMatchObject({ title: "Hosted code interpreter", difficulty: "M", technologies: ["sandboxes", "workers"] });

    const list = await (await app.request("https://r.test/api/discoveries?breakthrough=true&tag=sandboxing", {}, e)).json<any>();
    expect(list.discoveries.map((x: any) => x.slug)).toContain(res.slug);

    // A report arriving after analysis is attached to the discovery.
    const other = await createSource();
    await ingestItems(env.DB, other, [item({ externalId: "late", url: "https://news.example.com/sandboxes?utm_source=x" })], NOW);
    const detail2 = await (await app.request(`https://r.test/api/discoveries/${res.slug}`, {}, e)).json<any>();
    expect(detail2.discovery.sources.map((s: any) => s.role)).toEqual(["primary", "discussion", "corroborating"]);
  });

  it("lowers novelty when recent discoveries share its topics", async () => {
    const { env: e } = makeEnv();
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "first" }), item({ externalId: "second" })], NOW);
    const { ai } = fakeAi(() => sampleAnalysis());
    for (const x of ["first", "second"]) {
      const id = await idOf(x);
      await env.DB.prepare("UPDATE raw_items SET status = 'queued_analysis' WHERE id = ?").bind(id).run();
      await runAnalysis(e, ai, id);
    }
    const nov = await env.DB.prepare(
      "SELECT sc.value, sc.method FROM scores sc JOIN discoveries d ON d.id = sc.discovery_id WHERE d.primary_item_id = ? AND sc.dimension = 'novelty'",
    ).bind(await idOf("second")).first<any>();
    expect(nov.method).toBe("llm+computed");
    expect(nov.value).toBeLessThan(8);
  });

  it("marks non-substantive items as triaged out without creating a discovery", async () => {
    const { env: e } = makeEnv();
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "fluff" })], NOW);
    const id = await idOf("fluff");
    await env.DB.prepare("UPDATE raw_items SET status = 'queued_analysis' WHERE id = ?").bind(id).run();
    const { ai } = fakeAi(() => sampleAnalysis({ is_substantive: false }));
    expect(await runAnalysis(e, ai, id)).toEqual({ skipped: "not substantive" });
    expect((await status(id)).status).toBe("triaged_out");
  });

  it("returns invalid outputs to the queue and fails after 3 attempts", async () => {
    const { env: e } = makeEnv();
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "bad" })], NOW);
    const id = await idOf("bad");
    const { ai } = fakeAi(() => ({ nonsense: true }));
    for (let i = 1; i <= 3; i++) {
      await env.DB.prepare("UPDATE raw_items SET status = 'queued_analysis' WHERE id = ?").bind(id).run();
      await runAnalysis(e, ai, id);
      expect((await status(id)).status).toBe(i < 3 ? "triaged_in" : "failed");
    }
  });

  it("skips items that are not queued (no double analysis)", async () => {
    const { env: e } = makeEnv();
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "notq" })], NOW);
    const { ai, calls } = fakeAi(() => sampleAnalysis());
    expect(await runAnalysis(e, ai, await idOf("notq"))).toEqual({ skipped: "status is new" });
    expect(calls).toHaveLength(0);
  });
});

describe("queue consumer and recovery", () => {
  it("retries messages when the model binding fails", async () => {
    const { env: e } = makeEnv();
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "cap" })], NOW);
    const id = await idOf("cap");
    await env.DB.prepare("UPDATE raw_items SET status = 'queued_analysis' WHERE id = ?").bind(id).run();
    const { ai } = fakeAi(() => new Error("capacity"));
    const msg = { body: { kind: "analyze", itemId: id }, attempts: 1, ack: vi.fn(), retry: vi.fn() };
    await handleAnalyzeBatch({ messages: [msg], queue: "radar-analyze" } as any, e, ai);
    expect(msg.retry).toHaveBeenCalledWith({ delaySeconds: 120 });
    expect((await status(id)).status).toBe("queued_analysis");
  });

  it("recovers items stuck in queued states", async () => {
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "stuck1" }), item({ externalId: "stuck2" })], NOW);
    const old = new Date(NOW.getTime() - 4 * 3600_000).toISOString();
    await env.DB.prepare("UPDATE raw_items SET status = 'queued_analysis', queued_at = ? WHERE external_id = 'stuck1'").bind(old).run();
    await env.DB.prepare("UPDATE raw_items SET status = 'queued_triage', queued_at = ?, analysis_attempts = 2 WHERE external_id = 'stuck2'").bind(old).run();
    expect(await recoverStuckItems(env.DB, NOW)).toBe(2);
    expect(await status(await idOf("stuck1"))).toMatchObject({ status: "triaged_in", analysis_attempts: 1 });
    expect(await status(await idOf("stuck2"))).toMatchObject({ status: "failed" });
  });
});

describe("admin analyze + usage API", () => {
  it("queues explicit items and reports AI usage", async () => {
    const { env: e, sent } = makeEnv({ ADMIN_TOKEN: "tok", ANALYSIS_ENABLED: "false" });
    const s = await createSource();
    await ingestItems(env.DB, s, [item({ externalId: "adm" })], NOW);
    const app = buildApp();
    const res = await app.request("https://r.test/api/admin/analyze", { method: "POST", headers: { authorization: "Bearer tok", "content-type": "application/json" }, body: JSON.stringify({ itemIds: [await idOf("adm"), 987654] }) }, e);
    expect(res.status).toBe(202);
    const body = await res.json<any>();
    expect(body.queued).toHaveLength(1);
    expect(body.rejected).toEqual([{ id: 987654, reason: "not found" }]);
    expect(sent).toHaveLength(1);

    await env.DB.prepare("INSERT INTO ai_calls (stage, model, status, input_tokens, output_tokens, latency_ms, created_at) VALUES ('analysis', 'm', 'ok', 100, 50, 900, ?)").bind(new Date().toISOString()).run();
    const usage = await (await app.request("https://r.test/api/ai/usage?days=1", {}, e)).json<any>();
    expect(usage.config).toMatchObject({ enabled: false, analysisModel: env.ANALYSIS_MODEL });
    expect(usage.usage[0]).toMatchObject({ stage: "analysis", calls: 1, input_tokens: 100, output_tokens: 50 });
  });
});
