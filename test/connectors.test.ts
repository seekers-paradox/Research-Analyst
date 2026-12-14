import { afterEach, describe, expect, it } from "vitest";
import { parseFeed } from "../src/sources/feed-parser";
import { arxivConnector, arxivId } from "../src/sources/connectors/arxiv";
import { githubReleasesConnector, githubSearchConnector } from "../src/sources/connectors/github";
import { hnConnector } from "../src/sources/connectors/hn";
import { rssConnector } from "../src/sources/connectors/rss";
import type { FetchContext, SourceRow } from "../src/sources/types";
import { ARXIV, ATOM, GITHUB_RELEASES, GITHUB_SEARCH, HN, RDF, RSS2 } from "./fixtures/feeds";
import { mockFetch } from "./helpers";

const ctx: FetchContext = { userAgent: "TestAgent/1.0", etag: null, lastModified: null, now: new Date("2026-12-14T00:00:00Z") };
const src = (over: Partial<SourceRow>): SourceRow =>
  ({ id: 1, slug: "s", name: "s", type: "rss", url: "https://example.com/feed", category: "dev_tools", organization: null, config_json: "{}", enabled: 1, poll_interval_min: 60, consecutive_failures: 0, ...over }) as SourceRow;

let restore: (() => void) | undefined;
afterEach(() => restore?.());

describe("parseFeed", () => {
  it("parses RSS 2.0 with content:encoded, dc:creator and CDATA", () => {
    const f = parseFeed(RSS2);
    expect(f.format).toBe("rss");
    const first = f.entries[0]!;
    expect(first.title).toBe("Introducing Durable Tool Sandboxes & faster cold starts");
    expect(first.id).toBe("post-1001");
    expect(first.author).toBe("Jane Doe");
    expect(first.published).toBe("Fri, 11 Dec 2026 14:00:00 GMT");
    expect(first.content).toContain("Durable Tool Sandboxes");
    expect(first.content).not.toContain("alert");
    expect(f.entries[1]!.content).toBe("Escaped HTML body");
  });
  it("parses Atom, choosing the alternate link and published over updated", () => {
    const f = parseFeed(ATOM);
    expect(f.format).toBe("atom");
    expect(f.entries[0]).toMatchObject({ title: "Release notes: v2.0", link: "https://atom.example.com/v2", published: "2026-12-10T09:30:00Z", author: "Alice, Bob", content: "Full content of the release." });
    expect(f.entries[1]!.published).toBe("2026-12-09T00:00:00Z");
  });
  it("parses RSS 1.0 (RDF)", () => {
    const f = parseFeed(RDF);
    expect(f.format).toBe("rdf");
    expect(f.entries[0]).toMatchObject({ title: "RDF item", link: "https://rdf.example.com/a", published: "2026-12-08T10:00:00Z" });
  });
  it("rejects non-feeds", () => {
    expect(() => parseFeed("<html><body>hi</body></html>")).toThrow(/unrecognised feed format/);
  });
});

describe("rssConnector", () => {
  it("maps entries, skips unattributable ones, and sends a User-Agent", async () => {
    const m = mockFetch({ "https://example.com/feed": () => new Response(RSS2, { headers: { etag: '"abc"' } }) });
    restore = m.restore;
    const r = await rssConnector.fetch(src({}), {}, ctx);
    expect(r.items).toHaveLength(3);
    expect(r.etag).toBe('"abc"');
    expect(m.calls[0]!.headers.get("user-agent")).toBe("TestAgent/1.0");
  });
  it("uses conditional GET and reports 304 as not modified", async () => {
    const m = mockFetch({ "https://example.com/feed": (req) => new Response(null, { status: req.headers.get("if-none-match") === '"abc"' ? 304 : 200 }) });
    restore = m.restore;
    const r = await rssConnector.fetch(src({}), {}, { ...ctx, etag: '"abc"' });
    expect(r.notModified).toBe(true);
  });
  it("throws a retryable HttpError on 503", async () => {
    restore = mockFetch({ "https://example.com/feed": () => new Response("down", { status: 503, headers: { "retry-after": "120" } }) }).restore;
    await expect(rssConnector.fetch(src({}), {}, ctx)).rejects.toMatchObject({ status: 503, retryable: true, retryAfterSec: 120 });
  });
});

describe("arxivConnector", () => {
  it("extracts version-less ids and canonical abs URLs", async () => {
    restore = mockFetch({ "https://export.arxiv.org": () => new Response(ARXIV) }).restore;
    const r = await arxivConnector.fetch(src({ type: "arxiv", url: "https://export.arxiv.org/api/query?search_query=cat:cs.AI" }), {}, ctx);
    expect(r.items[0]).toMatchObject({
      externalId: "arxiv:2612.01234",
      url: "https://arxiv.org/abs/2612.01234",
      title: "Speculative Tool Execution for Low-Latency LLM Agents",
      publishedRaw: "2026-12-10T18:00:00Z",
      author: "A. Researcher, B. Scientist",
    });
    expect(arxivId("https://arxiv.org/pdf/2401.00001v3.pdf")).toBe("2401.00001");
  });
});

describe("hnConnector", () => {
  it("builds the Algolia query and keeps article URL with HN thread as discussion", async () => {
    const m = mockFetch({ "https://hn.algolia.com": () => new Response(HN) });
    restore = m.restore;
    const r = await hnConnector.fetch(src({ type: "hn", url: "https://hn.algolia.com/api/v1/search_by_date" }), { minPoints: 100, lookbackHours: 24 }, ctx);
    const q = new URL(m.calls[0]!.url);
    expect(q.searchParams.get("numericFilters")).toBe(`points>=100,created_at_i>${Math.floor(ctx.now.getTime() / 1000) - 86400}`);
    expect(r.items).toHaveLength(2);
    expect(r.items[0]).toMatchObject({ url: "https://blog.example.com/durable-tool-sandboxes/", discussionUrl: "https://news.ycombinator.com/item?id=40000001", metrics: { hn_points: 420, hn_comments: 180 } });
    expect(r.items[1]).toMatchObject({ url: "https://news.ycombinator.com/item?id=40000002", content: "Curious & interested" });
  });
});

describe("github connectors", () => {
  it("search: builds query, sends token, maps metrics", async () => {
    const m = mockFetch({ "https://api.github.com/search": () => new Response(GITHUB_SEARCH) });
    restore = m.restore;
    const r = await githubSearchConnector.fetch(src({ type: "github_search", url: "https://api.github.com/search/repositories" }), { query: "topic:mcp", minStars: 30, createdWithinDays: 7 }, { ...ctx, githubToken: "t0k" });
    expect(new URL(m.calls[0]!.url).searchParams.get("q")).toBe("created:>2026-12-07 stars:>=30 topic:mcp");
    expect(m.calls[0]!.headers.get("authorization")).toBe("Bearer t0k");
    expect(r.items[0]).toMatchObject({ externalId: "gh-repo:987654", metrics: { gh_stars: 2100, gh_forks: 90 }, publishedRaw: "2026-12-05T12:00:00Z" });
    expect(r.items[0]!.content).toContain("Topics: ai-agents, mcp");
  });
  it("releases: skips drafts and prereleases, tolerates one failing repo", async () => {
    restore = mockFetch({
      "https://api.github.com/repos/acme/sdk/": () => new Response(GITHUB_RELEASES),
      "https://api.github.com/repos/acme/gone/": () => new Response("{}", { status: 404 }),
    }).restore;
    const r = await githubReleasesConnector.fetch(src({ type: "github_releases", url: "https://api.github.com" }), { repos: ["acme/sdk", "acme/gone"] }, ctx);
    expect(r.items.map((i) => i.title)).toEqual(["acme/sdk v1.2.0"]);
    expect(r.errors).toHaveLength(1);
  });
  it("releases: fails permanently without repos", async () => {
    await expect(githubReleasesConnector.fetch(src({ type: "github_releases" }), {}, ctx)).rejects.toMatchObject({ name: "PermanentError" });
  });
});
