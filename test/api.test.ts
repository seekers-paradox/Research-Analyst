import { env } from "cloudflare:test";
import { describe, expect, it } from "vitest";
import { buildApp } from "../src/api/routes";
import type { CollectMessage } from "../src/pipeline/collect";
import type { Env } from "../src/env";
import { ingestItems } from "../src/pipeline/ingest";
import { createSource } from "./helpers";

const sent: CollectMessage[] = [];
const testEnv = {
  ...env,
  ADMIN_TOKEN: "secret-token",
  COLLECT_QUEUE: { send: async () => {}, sendBatch: async (m: { body: CollectMessage }[]) => void sent.push(...m.map((x) => x.body)) },
} as unknown as Env;
const app = buildApp();
const call = (path: string, init: RequestInit = {}, e: Env = testEnv) => app.request(`https://radar.test${path}`, init, e);
const admin = (path: string, method: string, body?: unknown) =>
  call(path, { method, headers: { authorization: "Bearer secret-token", "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });

describe("health", () => {
  it("reports stale before any scheduled run, with source and item summaries", async () => {
    const res = await call("/health");
    expect(res.status).toBe(200);
    const body = await res.json<any>();
    expect(body.status).toBe("stale");
    expect(body.sources).toHaveProperty("total");
  });
});

describe("read API", () => {
  it("lists items with filters and validates query params", async () => {
    const s = await createSource();
    await ingestItems(env.DB, s, [{ externalId: "1", url: "https://e.example.com/1", title: "Hello radar", content: "", publishedRaw: "2026-12-13T00:00:00Z", metrics: { gh_stars: 5 } }]);
    const res = await call(`/api/items?source=${s.slug}&status=new&limit=10`);
    const body = await res.json<any>();
    expect(body.items).toHaveLength(1);
    expect(body.items[0]).toMatchObject({ title: "Hello radar", source: s.slug, metrics: { gh_stars: 5 }, publishedAtConfidence: "source" });

    const bad = await call("/api/items?limit=9999&status=bogus");
    expect(bad.status).toBe(400);
    expect((await bad.json<any>()).issues.map((i: any) => i.path).sort()).toEqual(["limit", "status"]);
  });

  it("lists sources without exposing secrets", async () => {
    const body = await (await call("/api/sources")).json<any>();
    expect(Array.isArray(body.sources)).toBe(true);
    expect(JSON.stringify(body)).not.toContain("secret-token");
  });

  it("returns JSON 404 for unknown routes", async () => {
    expect((await call("/nope")).status).toBe(404);
  });
});

describe("admin API", () => {
  it("is disabled without ADMIN_TOKEN and rejects bad tokens", async () => {
    expect((await call("/api/admin/catalog/sync", { method: "POST" }, { ...testEnv, ADMIN_TOKEN: undefined })).status).toBe(503);
    expect((await call("/api/admin/catalog/sync", { method: "POST" })).status).toBe(401);
    expect((await call("/api/admin/catalog/sync", { method: "POST", headers: { authorization: "Bearer wrong" } })).status).toBe(401);
  });

  it("creates, validates, updates and resumes sources", async () => {
    const created = await admin("/api/admin/sources", "POST", {
      slug: "my-feed", name: "My feed", type: "rss", url: "https://my.example.com/feed", category: "dev_tools", pollIntervalMin: 60,
    });
    expect(created.status).toBe(201);
    expect((await created.json<any>()).source).toMatchObject({ slug: "my-feed", enabled: true, config: {} });

    expect((await admin("/api/admin/sources", "POST", { slug: "my-feed", name: "x", type: "rss", url: "https://a.example.com", category: "dev_tools" })).status).toBe(409);
    const invalid = await admin("/api/admin/sources", "POST", { slug: "Bad Slug", name: "", type: "ftp", url: "javascript:alert(1)", category: "x" });
    expect(invalid.status).toBe(400);

    await env.DB.prepare("UPDATE sources SET paused_reason = 'auto', consecutive_failures = 9 WHERE slug = 'my-feed'").run();
    const patched = await admin("/api/admin/sources/my-feed", "PATCH", { resume: true, pollIntervalMin: 240, enabled: false });
    expect((await patched.json<any>()).source).toMatchObject({ pausedReason: null, consecutiveFailures: 0, pollIntervalMin: 240, enabled: false });

    expect((await admin("/api/admin/sources/my-feed", "PATCH", { unknownField: 1 })).status).toBe(400);
    expect((await admin("/api/admin/sources/missing-feed", "PATCH", { enabled: true })).status).toBe(404);
  });

  it("enqueues a manual collection for chosen sources", async () => {
    const s = await createSource();
    const res = await admin("/api/admin/collect", "POST", { slugs: [s.slug], force: true });
    expect(res.status).toBe(202);
    expect((await res.json<any>()).enqueued).toEqual([s.slug]);
    expect(sent).toContainEqual({ sourceId: s.id, reason: "manual" });
  });

  it("rejects malformed JSON bodies", async () => {
    const res = await call("/api/admin/collect", { method: "POST", headers: { authorization: "Bearer secret-token" }, body: "{not json" });
    expect(res.status).toBe(400);
  });
});
