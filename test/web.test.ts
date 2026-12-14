import { env } from "cloudflare:test";
import { beforeAll, describe, expect, it } from "vitest";
import { buildApp } from "../src/api/routes";
import type { DiscoverySummary } from "../src/db/discoveries";
import { persistDiscovery } from "../src/analysis/persist";
import { ingestItems } from "../src/pipeline/ingest";
import { diversify } from "../src/web/routes";
import { sampleAnalysis, SOURCE_TEXT } from "./fixtures/ai";
import { createSource } from "./helpers";

const app = buildApp();
const get = (path: string, init: RequestInit = {}) => app.request(`https://radar.test${path}`, init, env);

async function makeDiscovery(opts: { title: string; org?: string; published?: string; sourceType?: "rss" | "arxiv" | "github_search"; analysis?: Parameters<typeof sampleAnalysis>[0]; sourceOrg?: string }) {
  const s = await createSource({ type: opts.sourceType ?? "rss", organization: opts.sourceOrg ?? null });
  const ext = crypto.randomUUID();
  await ingestItems(env.DB, s, [{ externalId: ext, url: `https://src.example.com/${ext}`, title: opts.title, content: `${SOURCE_TEXT} ${ext}`, publishedRaw: opts.published ?? new Date(Date.now() - 3600_000).toISOString() }]);
  const item = await env.DB.prepare(
    "SELECT i.*, s.type AS source_type, s.organization AS source_organization FROM raw_items i JOIN sources s ON s.id = i.source_id WHERE external_id = ?",
  ).bind(ext).first<any>();
  return persistDiscovery(env.DB, item, sampleAnalysis({ title: opts.title, organization: opts.org ?? "Example Cloud", ...opts.analysis }), { model: "@cf/test/model", promptVersion: "test" });
}

let main: Awaited<ReturnType<typeof makeDiscovery>>;
beforeAll(async () => {
  main = await makeDiscovery({ title: "Durable Tool Sandboxes <script>alert(1)</script>", org: "Cloudflare", sourceOrg: "Cloudflare" });
  await makeDiscovery({ title: "Speculative tool execution paper", sourceType: "arxiv", org: "Uni Lab", analysis: { scores: { ...sampleAnalysis().scores, novelty: { score: 5, rationale: "incremental" } } } });
  await makeDiscovery({ title: "Old news", published: "2026-01-01T00:00:00Z", org: "Old Co" });
});

describe("pages", () => {
  it("renders the Daily Radar with stats, discoveries and escaped content", async () => {
    const res = await get("/");
    expect(res.status).toBe(200);
    expect(res.headers.get("content-type")).toContain("text/html");
    const html = await res.text();
    expect(html).toContain("Daily Radar");
    expect(html).toContain("items collected (24 h)");
    expect(html).toContain(`/d/${main.slug}`);
    expect(html).not.toContain("<script>alert(1)</script>"); // escaped
    expect(html).toContain("&lt;script&gt;");
    expect(html).not.toContain("Old news"); // outside the window
  });

  it("sets a strict content security policy", async () => {
    const res = await get("/");
    const csp = res.headers.get("content-security-policy")!;
    expect(csp).toContain("script-src 'self'");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(res.headers.get("x-content-type-options")).toBe("nosniff");
  });

  it("renders the 9-section detail page with scores, quotes and inference labels", async () => {
    const html = await (await get(`/d/${main.slug}`)).text();
    for (const h of ["What happened?", "Explain it simply", "What problem existed before?", "How does it work?", "What changed?", "Why does it matter?", "What can developers build with it?", "What are its limitations?", "Original sources and references"]) {
      expect(html).toContain(h);
    }
    expect(html).toContain("From the source");
    expect(html).toContain("Analysis — not stated in the source");
    expect(html).toContain("Developer adoption");
    expect(html).toContain("from data");
    expect(html).toContain("Hosted code interpreter");
    expect(html).not.toContain("500 concurrent"); // fabricated fact never shown
    expect(html).toContain('rel="noopener noreferrer nofollow"');
    expect(html).toMatch(/\d+ of \d+ statements are backed by a verified quote/);
  });

  it("returns an HTML 404 for unknown discoveries and JSON 404 for unknown API routes", async () => {
    const page = await get("/d/does-not-exist");
    expect(page.status).toBe(404);
    expect(await page.text()).toContain("Page not found");
    const api = await get("/api/nope");
    expect(api.status).toBe(404);
    expect(await api.json()).toEqual({ error: "not_found" });
  });

  it("section pages filter correctly", async () => {
    expect(await (await get("/breakthroughs")).text()).toContain(`/d/${main.slug}`);
    const research = await (await get("/research")).text();
    expect(research).toContain("Speculative tool execution paper");
    expect(research).not.toContain(`/d/${main.slug}`);
    expect(await (await get("/cloudflare")).text()).toContain(`/d/${main.slug}`);
    const opp = await (await get("/opportunities?difficulty=M")).text();
    expect(opp).toContain("Hosted code interpreter");
    expect(await (await get("/opportunities?difficulty=L")).text()).toContain("No build ideas yet");
    expect(await (await get("/topics/sandboxing")).text()).toContain(`/d/${main.slug}`);
    expect((await get("/opportunities?difficulty=bogus&page=-3")).status).toBe(200); // bad params are ignored, not errors
  });

  it("trends page shows raw topic signals and says they are not confirmed trends", async () => {
    const html = await (await get("/trends")).text();
    expect(html).toContain("signals, not confirmed trends");
    expect(html).toContain("sandboxing");
  });

  it("serves CSS and JS assets", async () => {
    const css = await get("/assets/app.css");
    expect(css.headers.get("content-type")).toContain("text/css");
    expect(await css.text()).toContain(".w50 { width: 50%; }");
    expect((await get("/assets/app.js")).headers.get("content-type")).toContain("javascript");
  });
});

describe("bookmarks", () => {
  const json = { "content-type": "application/json" };
  it("saves with a note, lists, shows on the saved page, and removes", async () => {
    expect((await get(`/api/bookmarks/${main.slug}`, { method: "PUT", headers: json, body: JSON.stringify({ note: "try this" }) })).status).toBe(200);
    const list = await (await get("/api/bookmarks")).json<any>();
    expect(list.bookmarks[0]).toMatchObject({ slug: main.slug, saved: true, savedNote: "try this" });
    expect(await (await get("/saved")).text()).toContain(`/d/${main.slug}`);
    expect(await (await get(`/d/${main.slug}`)).text()).toContain("try this");
    expect((await get(`/api/bookmarks/${main.slug}`, { method: "DELETE" })).status).toBe(200);
    expect(await (await get("/saved")).text()).toContain("Nothing saved yet");
  });

  it("rejects cross-origin writes, non-JSON bodies, bad slugs and unknown discoveries", async () => {
    expect((await get(`/api/bookmarks/${main.slug}`, { method: "PUT", headers: { ...json, origin: "https://evil.example" }, body: "{}" })).status).toBe(403);
    expect((await get(`/api/bookmarks/${main.slug}`, { method: "PUT", headers: { "content-type": "text/plain" }, body: "{}" })).status).toBe(415);
    expect((await get(`/api/bookmarks/BAD%20SLUG`, { method: "PUT", headers: json, body: "{}" })).status).toBe(400);
    expect((await get(`/api/bookmarks/no-such-thing-1`, { method: "PUT", headers: json, body: "{}" })).status).toBe(404);
    expect((await get(`/api/bookmarks/${main.slug}`, { method: "PUT", headers: json, body: JSON.stringify({ note: "x".repeat(3000) }) })).status).toBe(400);
  });
});

describe("diversify", () => {
  const d = (org: string | null, source = "s"): DiscoverySummary => ({ organization: org, source } as unknown as DiscoverySummary);
  it("caps items per organisation while keeping order", () => {
    const out = diversify([d("A"), d("A"), d("A"), d("B"), d(null, "hn"), d(null, "hn"), d(null, "hn")], 2, 10);
    expect(out.map((x) => x.organization ?? x.source)).toEqual(["A", "A", "B", "hn", "hn"]);
  });
});
