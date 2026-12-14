import { env } from "cloudflare:test";
import { describe, expect, it } from "vitest";
import { ingestItems } from "../src/pipeline/ingest";
import type { NormalizedItem } from "../src/sources/types";
import { createSource } from "./helpers";

const now = new Date("2026-12-14T00:00:00Z");
const item = (over: Partial<NormalizedItem> = {}): NormalizedItem => ({
  externalId: crypto.randomUUID(),
  url: `https://site.example.com/${crypto.randomUUID()}`,
  title: `Unique title ${crypto.randomUUID()}`,
  publishedRaw: "2026-12-13T10:00:00Z",
  content: "body",
  ...over,
});

async function rowsFor(sourceId: number) {
  const { results } = await env.DB.prepare("SELECT * FROM raw_items WHERE source_id = ? ORDER BY id").bind(sourceId).all<Record<string, any>>();
  return results;
}

describe("ingestItems", () => {
  it("inserts new items with validated dates and canonical URLs", async () => {
    const s = await createSource();
    const stats = await ingestItems(env.DB, s, [
      item({ externalId: "a", url: "https://www.site.example.com/post/?utm_source=x", publishedRaw: "Fri, 11 Dec 2026 14:00:00 GMT" }),
      item({ externalId: "b", publishedRaw: "2040-01-01T00:00:00Z" }),
      item({ externalId: "", title: "invalid" }),
    ], now);
    expect(stats).toMatchObject({ received: 3, inserted: 2, invalidItems: 1, missingDates: 1 });
    const rows = await rowsFor(s.id);
    expect(rows[0]).toMatchObject({ canonical_url: "https://site.example.com/post", published_at: "2026-12-11T14:00:00.000Z", published_at_confidence: "source", status: "new" });
    expect(rows[1]).toMatchObject({ published_at: null, published_at_confidence: "missing" });
  });

  it("is idempotent: re-ingesting the same items only refreshes metrics", async () => {
    const s = await createSource({ type: "hn" });
    const it1 = item({ externalId: "hn:1", metrics: { hn_points: 100 } });
    await ingestItems(env.DB, s, [it1], now);
    const stats = await ingestItems(env.DB, s, [{ ...it1, metrics: { hn_points: 350 } }], now);
    expect(stats).toMatchObject({ inserted: 0, updated: 1 });
    const rows = await rowsFor(s.id);
    expect(rows).toHaveLength(1);
    expect(JSON.parse(rows[0]!.metrics_json)).toEqual({ hn_points: 350 });
  });

  it("marks the same URL from another source as a duplicate of the original", async () => {
    const blog = await createSource();
    const hn = await createSource({ type: "hn" });
    await ingestItems(env.DB, blog, [item({ externalId: "post", url: "https://blog.example.com/launch" })], now);
    const [original] = await rowsFor(blog.id);
    const stats = await ingestItems(env.DB, hn, [item({ externalId: "hn:9", url: "https://blog.example.com/launch/?utm_source=hn", discussionUrl: "https://news.ycombinator.com/item?id=9", metrics: { hn_points: 500 } })], now);
    expect(stats.duplicates.url).toBe(1);
    const [dup] = await rowsFor(hn.id);
    expect(dup).toMatchObject({ status: "duplicate", duplicate_of: original!.id, duplicate_reason: "url", discussion_url: "https://news.ycombinator.com/item?id=9" });
  });

  it("detects identical content under different URLs", async () => {
    const a = await createSource();
    const b = await createSource();
    const content = "A long enough body of text that describes a launch in detail. ".repeat(5);
    await ingestItems(env.DB, a, [item({ content })], now);
    const stats = await ingestItems(env.DB, b, [item({ content: content.toUpperCase() })], now);
    expect(stats.duplicates.content).toBe(1);
  });

  it("detects near-identical titles across sources, but not different versions", async () => {
    const a = await createSource();
    const b = await createSource();
    await ingestItems(env.DB, a, [item({ title: "Example Corp launches Durable Tool Sandboxes for AI agents" }), item({ title: "examplecorp/agent-kit release v3.1.0 notes" })], now);
    const stats = await ingestItems(env.DB, b, [
      item({ title: "Example Corp launches durable tool sandboxes for AI agents!" }),
      item({ title: "examplecorp/agent-kit release v3.2.0 notes" }),
    ], now);
    expect(stats.duplicates.title).toBe(1);
    expect(stats.inserted).toBe(1);
  });

  it("dedupes within a single batch", async () => {
    const s = await createSource();
    const stats = await ingestItems(env.DB, s, [
      item({ externalId: "x1", url: "https://same.example.com/p" }),
      item({ externalId: "x2", url: "https://same.example.com/p#comments" }),
      item({ externalId: "x1", url: "https://same.example.com/p" }),
    ], now);
    expect(stats).toMatchObject({ inserted: 1, duplicates: { url: 1 } });
  });
});
