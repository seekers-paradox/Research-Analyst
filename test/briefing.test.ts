import { env } from "cloudflare:test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { WorkflowStep } from "cloudflare:workers";
import { buildApp } from "../src/api/routes";
import { persistDiscovery } from "../src/analysis/persist";
import { generateBriefingContent, type BriefingSource } from "../src/briefing/generate";
import { planBriefing, runBriefing, runBriefingSteps, startScheduledBriefing } from "../src/briefing/run";
import { briefingDate, loadCandidates, selectForBriefing, type BriefingCandidate } from "../src/briefing/select";
import { getBriefing, loadBriefingSources, renderBriefingMarkdown } from "../src/briefing/store";
import type { Env } from "../src/env";
import { ingestItems } from "../src/pipeline/ingest";
import { fakeAi, sampleAnalysis, SOURCE_TEXT } from "./fixtures/ai";
import { createSource } from "./helpers";

// 20:30 IST on 14 Dec 2026 = 15:00 UTC.
const WINDOW_END = new Date("2026-12-14T15:00:00Z");
const hoursAgo = (h: number) => new Date(WINDOW_END.getTime() - h * 3600_000).toISOString();

async function makeDiscovery(o: { title: string; org: string; hoursAgo: number; score?: number; confidence?: string; category?: string; tags: string[] }) {
  const s = await createSource({ type: "rss", organization: null });
  const ext = crypto.randomUUID();
  await ingestItems(env.DB, s, [{ externalId: ext, url: `https://src.example.com/${ext}`, title: o.title, content: `${SOURCE_TEXT} ${ext}`, publishedRaw: hoursAgo(o.hoursAgo) }], WINDOW_END);
  const item = await env.DB.prepare(
    "SELECT i.*, s.type AS source_type, s.organization AS source_organization FROM raw_items i JOIN sources s ON s.id = i.source_id WHERE external_id = ?",
  ).bind(ext).first<any>();
  const d = await persistDiscovery(env.DB, item, sampleAnalysis({ title: o.title, organization: o.org, tags: o.tags, category: (o.category ?? "ai_agents") as any }), { model: "@cf/test/model", promptVersion: "test" });
  await env.DB.prepare("UPDATE discoveries SET composite_score = ?, confidence = ?, published_at = ? WHERE id = ?")
    .bind(o.score ?? 7.5, o.confidence ?? "high", hoursAgo(o.hoursAgo), d.discoveryId)
    .run();
  return { ...d, id: d.discoveryId };
}

async function reset() {
  await env.DB.batch([
    env.DB.prepare("DELETE FROM briefing_items"),
    env.DB.prepare("DELETE FROM briefings"),
    env.DB.prepare("DELETE FROM discoveries"),
    env.DB.prepare("DELETE FROM ai_calls"),
  ]);
}

const cand = (id: number, over: Partial<BriefingCandidate> = {}): BriefingCandidate => ({
  id, slug: `d${id}`, title: `Item ${id}`, organization: `Org ${id}`, category: `cat${id}`, publishedAt: hoursAgo(2), score: 8 - id / 100, tags: [`t${id}`], ...over,
});

function modelOutput(sources: { id: number }[], over: Record<string, unknown> = {}) {
  return {
    items: sources.map((s) => ({ id: s.id, why_it_matters: `matters ${s.id}`, newly_possible: `possible ${s.id}`, what_to_learn: `learn ${s.id}`, what_to_build: `build ${s.id}` })),
    big_picture: { text: "Agent tooling is moving toward cheap isolation.", discovery_ids: sources.slice(0, 2).map((s) => s.id) },
    build_of_day: { title: "Sandboxed agent runner", problem: "p", target_user: "u", solution: "s", technologies: ["Workers"], mvp_scope: "m", difficulty: "S", why_today: "w", based_on: [sources[0]!.id] },
    ...over,
  };
}

/** Minimal stand-in for the Workflows step API: runs callbacks, applying retries like the runtime does. */
function fakeStep() {
  const names: string[] = [];
  const step = {
    async do(name: string, a: unknown, b?: unknown) {
      names.push(name);
      const fn = (typeof a === "function" ? a : b) as () => Promise<unknown>;
      const limit = typeof a === "object" && a && "retries" in a ? (a as any).retries.limit : 0;
      for (let attempt = 0; ; attempt++) {
        try {
          return await fn();
        } catch (err) {
          if (attempt >= limit) throw err;
        }
      }
    },
  } as unknown as WorkflowStep;
  return { step, names };
}

describe("selectForBriefing", () => {
  it("returns at most 7, highest score first, capped per organisation and category", () => {
    const cs = [
      ...[1, 2, 3].map((i) => cand(i, { organization: "Acme", score: 9.5 - i / 10 })), // 3rd Acme item is capped
      ...[4, 5, 6, 7].map((i) => cand(i, { category: "papers" })), // 4th paper is capped
      ...[8, 9, 10, 11].map((i) => cand(i)),
    ];
    const s = selectForBriefing(cs, WINDOW_END);
    expect(s.ids).toHaveLength(7);
    expect(s.ids.slice(0, 2)).toEqual([1, 2]);
    expect(s.ids).not.toContain(3);
    expect(s.ids.filter((id) => id >= 4 && id <= 7)).toHaveLength(3);
    expect(s.skipped.map((x) => x.id)).toEqual(expect.arrayContaining([3]));
  });

  it("skips near-repeats of a story already chosen", () => {
    const s = selectForBriefing([cand(1, { tags: ["a", "b", "c"] }), cand(2, { tags: ["a", "b", "c", "d"] }), cand(3, { tags: ["a", "z"] })], WINDOW_END);
    expect(s.ids).toEqual([1, 3]);
    expect(s.skipped[0]!.reason).toContain("repeats");
  });

  it("backfills from 24–48 h only while there are fewer than five recent items", () => {
    const recent = [1, 2, 3].map((i) => cand(i));
    const older = [4, 5, 6].map((i) => cand(i, { publishedAt: hoursAgo(30) }));
    const s = selectForBriefing([...recent, ...older], WINDOW_END);
    expect(s.ids).toEqual([1, 2, 3, 4, 5]);
    expect(s.older).toEqual([4, 5]);

    const full = selectForBriefing([...[1, 2, 3, 4, 5].map((i) => cand(i)), cand(6, { publishedAt: hoursAgo(30), score: 10 })], WINDOW_END);
    expect(full.ids).toEqual([1, 2, 3, 4, 5]);
    expect(full.older).toEqual([]);
  });

  it("returns nothing on a quiet day", () => {
    expect(selectForBriefing([], WINDOW_END).ids).toEqual([]);
  });

  it("dates the briefing in the display time zone", () => {
    expect(briefingDate(WINDOW_END, "Asia/Kolkata")).toBe("2026-12-14");
    expect(briefingDate(new Date("2026-12-14T19:00:00Z"), "Asia/Kolkata")).toBe("2026-12-15"); // 00:30 IST
  });
});

describe("loadCandidates", () => {
  beforeEach(reset);

  it("only takes scored, dated, non-low-confidence discoveries from the last 48 h that weren't briefed on another day", async () => {
    const ok = await makeDiscovery({ title: "Fresh launch", org: "A", hoursAgo: 3, tags: ["a1"] });
    const low = await makeDiscovery({ title: "Low confidence", org: "B", hoursAgo: 3, confidence: "low", tags: ["b1"] });
    const weak = await makeDiscovery({ title: "Weak", org: "C", hoursAgo: 3, score: 4, tags: ["c1"] });
    const stale = await makeDiscovery({ title: "Stale", org: "D", hoursAgo: 60, tags: ["d1"] });
    const undated = await makeDiscovery({ title: "Undated", org: "E", hoursAgo: 3, tags: ["e1"] });
    await env.DB.prepare("UPDATE discoveries SET published_at = NULL WHERE id = ?").bind(undated.id).run();
    const briefed = await makeDiscovery({ title: "Already briefed", org: "F", hoursAgo: 30, tags: ["f1"] });
    const b = await env.DB.prepare("INSERT INTO briefings (date, status, window_start, window_end, created_at) VALUES ('2026-12-13', 'ready', 'x', 'y', 'z') RETURNING id").first<{ id: number }>();
    await env.DB.prepare("INSERT INTO briefing_items (briefing_id, discovery_id, position, older, why_it_matters, newly_possible, what_to_learn, what_to_build) VALUES (?, ?, 1, 0, '', '', '', '')").bind(b!.id, briefed.id).run();

    const ids = (await loadCandidates(env.DB, WINDOW_END, "2026-12-14", 6)).map((c) => c.id);
    expect(ids).toEqual([ok.id]);
    for (const d of [low, weak, stale, undated, briefed]) expect(ids).not.toContain(d.id);
  });
});

describe("generateBriefingContent", () => {
  beforeEach(reset);

  async function sources(n: number): Promise<BriefingSource[]> {
    const ds = [];
    for (let i = 0; i < n; i++) ds.push(await makeDiscovery({ title: `Story ${i}`, org: `Org${i}`, hoursAgo: 2 + i, tags: [`g${i}`] }));
    return loadBriefingSources(env.DB, ds.map((d) => d.id));
  }

  it("keeps only selected ids, fills missing items from stored analysis, and validates references", async () => {
    const src = await sources(3);
    const out = modelOutput(src);
    out.items = [out.items[0]!, { ...out.items[1]!, id: 99999 }]; // one hallucinated id, item 2 and 3 missing
    out.big_picture = { text: "pattern", discovery_ids: [src[0]!.id, 99999] }; // only one valid ref
    const { ai, calls } = fakeAi(() => out);
    const c = await generateBriefingContent(ai, env.DB, "@cf/test/model", "2026-12-14", src);
    expect(calls).toHaveLength(1);
    expect(c.generation).toBe("model");
    expect(c.items.map((i) => i.id)).toEqual(src.map((s) => s.id));
    expect(c.items[0]!.whyItMatters).toBe(`matters ${src[0]!.id}`);
    expect(c.items[1]!.whyItMatters).toBe(src[1]!.whyItMatters); // from stored analysis
    expect(c.bigPicture).toBeNull(); // needs ≥2 supporting items
    expect(c.buildOfDay?.basedOn).toEqual([src[0]!.id]);
    // The prompt contains only the stored analysis of selected items.
    expect(JSON.stringify(calls[0]!.inputs.messages)).toContain(`id ${src[2]!.id}: Story 2`);
  });

  it("drops a Build of the Day that cites nothing from today, and the Big Picture below three items", async () => {
    const src = await sources(2);
    const out = modelOutput(src, { build_of_day: { ...modelOutput(src).build_of_day, based_on: [424242] } });
    const { ai, calls } = fakeAi(() => out);
    const c = await generateBriefingContent(ai, env.DB, "@cf/test/model", "2026-12-14", src);
    expect(c.buildOfDay).toBeNull();
    expect(c.bigPicture).toBeNull();
    expect(JSON.stringify(calls[0]!.inputs.messages)).toContain("set big_picture to null");
  });

  it("falls back to stored analyses when the model output is unusable", async () => {
    const src = await sources(3);
    const { ai, calls } = fakeAi(() => "not json at all");
    const c = await generateBriefingContent(ai, env.DB, "@cf/test/model", "2026-12-14", src);
    expect(calls.length).toBe(2); // original + one repair attempt
    expect(c.generation).toBe("fallback");
    expect(c.bigPicture).toBeNull(); // never invented without the model
    expect(c.items.map((i) => i.newlyPossible)).toEqual(src.map((s) => s.newCapability));
    expect(c.buildOfDay?.title).toBe(src[0]!.opportunities[0]!.title);
  });

  it("throws binding errors so the workflow step can retry", async () => {
    const src = await sources(1);
    const { ai } = fakeAi(() => new Error("AI binding unavailable"));
    await expect(generateBriefingContent(ai, env.DB, "@cf/test/model", "2026-12-14", src)).rejects.toThrow("AI binding unavailable");
  });

  it("makes no model call on a quiet day", async () => {
    const { ai, calls } = fakeAi(() => ({}));
    const c = await generateBriefingContent(ai, env.DB, "@cf/test/model", "2026-12-14", []);
    expect(calls).toHaveLength(0);
    expect(c.items).toEqual([]);
  });
});

describe("runBriefing", () => {
  beforeEach(reset);

  it("produces a ready briefing, renders markdown with sources, and is idempotent unless regenerated", async () => {
    const a = await makeDiscovery({ title: "Alpha", org: "A", hoursAgo: 2, score: 9, tags: ["x1"] });
    const b = await makeDiscovery({ title: "Beta", org: "B", hoursAgo: 4, score: 8, tags: ["y1"] });
    const c = await makeDiscovery({ title: "Gamma", org: "C", hoursAgo: 30, score: 8.5, tags: ["z1"] });
    const { ai, calls } = fakeAi((_m, inputs) => {
      const ids = [...String(inputs.messages[1].content).matchAll(/### id (\d+)/g)].map((m) => ({ id: Number(m[1]) }));
      return modelOutput(ids);
    });

    const r = await runBriefing(env, ai, { windowEnd: WINDOW_END.toISOString() });
    expect(r).toMatchObject({ date: "2026-12-14", status: "ready", items: 3, generation: "model" });

    const view = (await getBriefing(env.DB, "2026-12-14"))!;
    expect(view.items.map((i) => i.title)).toEqual(["Alpha", "Beta", "Gamma"]);
    expect(view.items[2]!.older).toBe(true);
    expect(view.bigPicture?.refs.map((x) => x.slug)).toEqual([a.slug, b.slug]);
    expect(view.buildOfDay?.basedOn[0]!.slug).toBe(a.slug);
    expect(view.markdown).toContain("The Build of the Day");
    expect(view.markdown).toContain("The Big Picture");
    expect(view.markdown).toContain("https://src.example.com/");
    expect(view.markdown).not.toContain("undefined");

    const again = await runBriefing(env, ai, { windowEnd: WINDOW_END.toISOString() });
    expect(again.status).toBe("skipped");
    expect(calls).toHaveLength(1);

    const regen = await runBriefing(env, ai, { windowEnd: WINDOW_END.toISOString(), regenerate: true });
    expect(regen.items).toBe(3); // its own items are still eligible for the same date
    expect(calls).toHaveLength(2);
    expect(c.id).toBeGreaterThan(0);
  });

  it("records a quiet day without calling the model", async () => {
    await makeDiscovery({ title: "Weak", org: "A", hoursAgo: 2, score: 3, tags: ["w"] });
    const { ai, calls } = fakeAi(() => ({}));
    const r = await runBriefing(env, ai, { windowEnd: WINDOW_END.toISOString() });
    expect(r).toMatchObject({ status: "quiet", items: 0 });
    expect(calls).toHaveLength(0);
    const view = (await getBriefing(env.DB, "2026-12-14"))!;
    expect(view.status).toBe("quiet");
    expect(view.markdown).toContain("Nothing met the bar");
  });

  it("still publishes from stored analyses when the model is unreachable", async () => {
    await makeDiscovery({ title: "Alpha", org: "A", hoursAgo: 2, tags: ["x1"] });
    const { ai } = fakeAi(() => new Error("binding down"));
    const r = await runBriefing(env, ai, { windowEnd: WINDOW_END.toISOString() });
    expect(r).toMatchObject({ status: "ready", items: 1, generation: "fallback" });
    const row = await env.DB.prepare("SELECT generation, error, model FROM briefings WHERE date = '2026-12-14'").first<any>();
    expect(row).toMatchObject({ generation: "fallback", model: null });
    expect(row.error).toContain("binding down");
    const page = await (await buildApp().request("https://radar.test/briefings/2026-12-14", {}, env)).text();
    expect(page).toContain("taken from each discovery&#39;s stored analysis");
    expect(page).not.toContain("written by a model");
  });
});

describe("briefing workflow", () => {
  beforeEach(reset);

  it("runs select → generate → persist as separate durable steps", async () => {
    await makeDiscovery({ title: "Alpha", org: "A", hoursAgo: 2, tags: ["x1"] });
    let n = 0;
    const { ai } = fakeAi((_m, inputs) => {
      if (++n === 1) return new Error("transient"); // first attempt fails, step retry succeeds
      const ids = [...String(inputs.messages[1].content).matchAll(/### id (\d+)/g)].map((m) => ({ id: Number(m[1]) }));
      return modelOutput(ids);
    });
    const { step, names } = fakeStep();
    const r = await runBriefingSteps(env, ai, { windowEnd: WINDOW_END.toISOString() }, step);
    expect(r).toMatchObject({ status: "ready", items: 1, generation: "model" });
    expect(names).toEqual(["select", "generate", "persist"]);
  });

  it("records the failure if persisting fails", async () => {
    await makeDiscovery({ title: "Alpha", org: "A", hoursAgo: 2, tags: ["x1"] });
    const { ai } = fakeAi((_m, inputs) => modelOutput([...String(inputs.messages[1].content).matchAll(/### id (\d+)/g)].map((m) => ({ id: Number(m[1]) }))));
    const { step, names } = fakeStep();
    const failing = { ...env, PUBLIC_BASE_URL: 42 as unknown as string } as Env; // makes markdown rendering throw
    await expect(runBriefingSteps(failing, ai, { windowEnd: WINDOW_END.toISOString() }, step)).rejects.toThrow();
    expect(names).toContain("record-failure");
    expect((await getBriefing(env.DB, "2026-12-14"))!.status).toBe("failed");
  });

  it("the cron starts one workflow instance per briefing date", async () => {
    const created: { id: string; params: unknown }[] = [];
    const wfEnv = {
      ...env,
      BRIEFING_WORKFLOW: {
        create: async (o: { id: string; params: unknown }) => {
          if (created.some((c) => c.id === o.id)) throw new Error("instance already exists");
          created.push(o);
        },
      },
    } as unknown as Env;
    expect(await startScheduledBriefing(wfEnv, WINDOW_END)).toBe("briefing-2026-12-14");
    await startScheduledBriefing(wfEnv, WINDOW_END); // duplicate is logged, not thrown
    expect(created).toEqual([{ id: "briefing-2026-12-14", params: { windowEnd: WINDOW_END.toISOString() } }]);
  });

  it("plans a skip when the date already has a briefing", async () => {
    await env.DB.prepare("INSERT INTO briefings (date, status, window_start, window_end, created_at) VALUES ('2026-12-14', 'quiet', 'x', 'y', 'z')").run();
    expect((await planBriefing(env, { windowEnd: WINDOW_END.toISOString() })).skip).toContain("already quiet");
  });
});

describe("briefing API and pages", () => {
  const app = buildApp();
  const testEnv = { ...env, ADMIN_TOKEN: "secret-token" } as unknown as Env;
  const get = (path: string) => app.request(`https://radar.test${path}`, {}, testEnv);

  beforeEach(async () => {
    await reset();
    await makeDiscovery({ title: "Alpha <b>bold</b>", org: "A", hoursAgo: 2, tags: ["x1"] });
    const { ai } = fakeAi((_m, inputs) => modelOutput([...String(inputs.messages[1].content).matchAll(/### id (\d+)/g)].map((m) => ({ id: Number(m[1]) }))));
    await runBriefing(env, ai, { windowEnd: WINDOW_END.toISOString() });
  });
  afterEach(() => vi.useRealTimers());

  it("lists and returns briefings as JSON", async () => {
    const list = await (await get("/api/briefings")).json<any>();
    expect(list.briefings[0]).toMatchObject({ date: "2026-12-14", status: "ready", itemCount: 1 });
    const one = await (await get("/api/briefings/2026-12-14")).json<any>();
    expect(one.briefing.items).toHaveLength(1);
    expect(one.briefing.markdown).toContain("Alpha");
    expect((await get("/api/briefings/2026-12-15")).status).toBe(404);
    expect((await get("/api/briefings/nope")).status).toBe(400);
  });

  it("renders the archive and the briefing page with escaped content", async () => {
    const archive = await (await get("/briefings")).text();
    expect(archive).toContain("/briefings/2026-12-14");
    const page = await (await get("/briefings/2026-12-14")).text();
    expect(page).toContain("The Build of the Day");
    expect(page).toContain("What you could build");
    expect(page).toContain("&lt;b&gt;bold&lt;/b&gt;");
    expect(page).toContain("fewer than three items"); // no Big Picture with one item
    expect((await get("/briefings/2026-12-15")).status).toBe(404);
  });

  it("shows a banner for today's briefing on the Daily Radar", async () => {
    vi.useFakeTimers({ now: WINDOW_END, toFake: ["Date"] });
    expect(await (await get("/")).text()).toContain("briefing is ready: <a href=\"/briefings/2026-12-14\">1 discovery worth your attention");
  });

  it("the admin endpoint requires the token and runs the briefing", async () => {
    expect((await app.request("https://radar.test/api/admin/briefing", { method: "POST" }, testEnv)).status).toBe(401);
    const res = await app.request(
      "https://radar.test/api/admin/briefing",
      { method: "POST", headers: { authorization: "Bearer secret-token", "content-type": "application/json" }, body: JSON.stringify({ windowEnd: WINDOW_END.toISOString() }) },
      testEnv,
    );
    expect(await res.json()).toMatchObject({ status: "skipped", date: "2026-12-14" });
  });
});
