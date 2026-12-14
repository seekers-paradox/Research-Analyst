import { env } from "cloudflare:test";
import type { CatalogSource } from "../src/sources/catalog";
import { insertSourceStatement, getSourceBySlug } from "../src/db/sources";
import type { SourceRow } from "../src/sources/types";

export async function createSource(overrides: Partial<CatalogSource> = {}): Promise<SourceRow> {
  const s: CatalogSource = {
    slug: `src-${crypto.randomUUID().slice(0, 8)}`,
    name: "Test source",
    type: "rss",
    url: "https://example.com/feed.xml",
    category: "dev_tools",
    organization: "Example",
    pollIntervalMin: 60,
    ...overrides,
  };
  await insertSourceStatement(env.DB, s, "fail").run();
  return (await getSourceBySlug(env.DB, s.slug))!;
}

/** Replaces global fetch with a router keyed by URL prefix. Returns the list of requested URLs. */
export function mockFetch(routes: Record<string, (req: Request) => Response | Promise<Response>>) {
  const calls: Request[] = [];
  const original = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = new Request(input, init);
    calls.push(req);
    const key = Object.keys(routes).find((p) => req.url.startsWith(p));
    if (!key) return new Response("no mock route for " + req.url, { status: 599 });
    return routes[key]!(req);
  }) as typeof fetch;
  return { calls, restore: () => (globalThis.fetch = original) };
}
