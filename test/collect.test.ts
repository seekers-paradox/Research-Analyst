import { env } from "cloudflare:test";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getSourceById, syncCatalog } from "../src/db/sources";
import { classifyError, collectSource, enqueueDueSources, handleCollectBatch, type CollectMessage } from "../src/pipeline/collect";
import { HttpError } from "../src/lib/http";
import { PermanentError } from "../src/lib/errors";
import { runScheduledCollection } from "../src/index";
import { SOURCE_CATALOG } from "../src/sources/catalog";
import type { Env } from "../src/env";
import { RSS2 } from "./fixtures/feeds";
import { createSource, mockFetch } from "./helpers";

let restore: (() => void) | undefined;
afterEach(() => restore?.());

function fakeQueue() {
  const sent: CollectMessage[] = [];
  const q = { send: async (b: CollectMessage) => void sent.push(b), sendBatch: async (msgs: { body: CollectMessage }[]) => void sent.push(...msgs.map((m) => m.body)) };
  return { sent, env: { ...env, COLLECT_QUEUE: q } as unknown as Env };
}

describe("collectSource", () => {
  it("stores items, records success and etag, and logs a job run", async () => {
    const s = await createSource({ url: "https://feed.example.com/rss" });
    restore = mockFetch({ "https://feed.example.com/rss": () => new Response(RSS2, { headers: { etag: '"v1"' } }) }).restore;
    const out = await collectSource(env, s.id, new Date("2026-12-14T00:00:00Z"));
    expect(out).toMatchObject({ status: "ok", stats: { inserted: 3, missingDates: 2 } });
    const after = await getSourceById(env.DB, s.id);
    expect(after).toMatchObject({ last_status: "ok", etag: '"v1"', consecutive_failures: 0, last_item_count: 3 });
    const job = await env.DB.prepare("SELECT * FROM job_runs WHERE subject = ? ORDER BY id DESC").bind(s.slug).first<any>();
    expect(job.status).toBe("ok");
  });

  it("records failures and auto-pauses after the threshold", async () => {
    const s = await createSource({ url: "https://broken.example.com/rss" });
    restore = mockFetch({ "https://broken.example.com": () => new Response("err", { status: 500 }) }).restore;
    const e = { ...env, SOURCE_FAILURE_PAUSE_THRESHOLD: "2" };
    await expect(collectSource(e, s.id)).rejects.toBeInstanceOf(HttpError);
    expect(await getSourceById(env.DB, s.id)).toMatchObject({ last_status: "error", consecutive_failures: 1, paused_reason: null });
    await expect(collectSource(e, s.id)).rejects.toBeInstanceOf(HttpError);
    expect((await getSourceById(env.DB, s.id))!.paused_reason).toMatch(/auto-paused/);
    expect(await collectSource(e, s.id)).toMatchObject({ status: "skipped" });
  });

  it("skips disabled sources", async () => {
    const s = await createSource({ enabled: false });
    expect(await collectSource(env, s.id)).toEqual({ status: "skipped", reason: "disabled" });
  });
});

describe("classifyError", () => {
  it("separates permanent from retryable errors", () => {
    expect(classifyError(new PermanentError("x")).permanent).toBe(true);
    expect(classifyError(new HttpError("nf", 404)).permanent).toBe(true);
    expect(classifyError(new HttpError("rl", 429, 30))).toEqual({ permanent: false, retryAfterSec: 30 });
    expect(classifyError(new HttpError("gh rl", 403, 600))).toEqual({ permanent: false, retryAfterSec: 600 });
    expect(classifyError(new HttpError("down", 503)).permanent).toBe(false);
    expect(classifyError(new Error("parse")).permanent).toBe(false);
  });
});

describe("handleCollectBatch", () => {
  it("acks successes and permanent failures, retries transient ones with backoff", async () => {
    const ok = await createSource({ url: "https://ok.example.com/rss" });
    const gone = await createSource({ url: "https://gone.example.com/rss" });
    const flaky = await createSource({ url: "https://flaky.example.com/rss" });
    restore = mockFetch({
      "https://ok.example.com": () => new Response(RSS2),
      "https://gone.example.com": () => new Response("", { status: 404 }),
      "https://flaky.example.com": () => new Response("", { status: 502 }),
    }).restore;
    const mk = (sourceId: number, attempts: number) => ({ body: { sourceId, reason: "schedule" as const }, attempts, ack: vi.fn(), retry: vi.fn() });
    const msgs = [mk(ok.id, 1), mk(gone.id, 1), mk(flaky.id, 2)];
    await handleCollectBatch({ messages: msgs, queue: "radar-collect" } as unknown as MessageBatch<CollectMessage>, env);
    expect(msgs[0]!.ack).toHaveBeenCalled();
    expect(msgs[1]!.ack).toHaveBeenCalled();
    expect(msgs[2]!.retry).toHaveBeenCalledWith({ delaySeconds: 240 });
  });
});

describe("scheduling", () => {
  it("enqueues only due, enabled, un-paused sources and marks them polled", async () => {
    const { sent, env: e } = fakeQueue();
    await env.DB.prepare("UPDATE sources SET enabled = 0").run(); // isolate from other tests in this file
    const now = new Date("2026-12-14T12:00:00Z");
    const due = await createSource({ pollIntervalMin: 60 });
    const recent = await createSource({ pollIntervalMin: 60 });
    await env.DB.prepare("UPDATE sources SET last_polled_at = ? WHERE id = ?").bind("2026-12-14T11:30:00Z", recent.id).run();
    const paused = await createSource();
    await env.DB.prepare("UPDATE sources SET paused_reason = 'x' WHERE id = ?").bind(paused.id).run();

    expect(await enqueueDueSources(e, now)).toEqual([due.slug]);
    expect(sent).toEqual([{ sourceId: due.id, reason: "schedule" }]);
    expect((await getSourceById(env.DB, due.id))!.last_polled_at).toBe(now.toISOString());
    expect(await enqueueDueSources(e, now)).toEqual([]); // not enqueued twice
    expect(await enqueueDueSources(e, now, { slugs: [recent.slug], force: true })).toEqual([recent.slug]);
  });

  it("cron run seeds the catalog once without overwriting edits, and logs the run", async () => {
    const { env: e } = fakeQueue();
    await runScheduledCollection(e, new Date("2026-12-14T12:00:00Z"));
    const first = SOURCE_CATALOG[0]!;
    await env.DB.prepare("UPDATE sources SET enabled = 0, poll_interval_min = 999 WHERE slug = ?").bind(first.slug).run();
    expect(await syncCatalog(env.DB)).toBe(0);
    const row = await env.DB.prepare("SELECT enabled, poll_interval_min FROM sources WHERE slug = ?").bind(first.slug).first<any>();
    expect(row).toEqual({ enabled: 0, poll_interval_min: 999 });
    const job = await env.DB.prepare("SELECT * FROM job_runs WHERE kind = 'schedule' ORDER BY id DESC").first<any>();
    expect(job.status).toBe("ok");
    expect(JSON.parse(job.stats_json).seeded).toBe(SOURCE_CATALOG.length);
  });
});
