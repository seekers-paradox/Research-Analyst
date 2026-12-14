import { httpGet } from "../../lib/http";
import { parseFeed } from "../feed-parser";
import type { Connector, NormalizedItem } from "../types";

/** "http://arxiv.org/abs/2412.01234v2" -> "2412.01234" */
export function arxivId(idOrUrl: string): string | null {
  const m = idOrUrl.match(/arxiv\.org\/(?:abs|pdf)\/([^\s?#]+?)(?:v\d+)?(?:\.pdf)?$/i);
  return m?.[1] ?? null;
}

/**
 * arXiv API (Atom). The source URL is the full query URL, e.g.
 * https://export.arxiv.org/api/query?search_query=cat:cs.AI&sortBy=submittedDate&sortOrder=descending&max_results=100
 * arXiv asks for at most one request every 3 seconds; one request per poll satisfies that.
 */
export const arxivConnector: Connector = {
  type: "arxiv",
  async fetch(source, _config, ctx) {
    const res = await httpGet(source.url, { userAgent: ctx.userAgent, timeoutMs: 30_000 });
    const feed = parseFeed(res.body);
    const items: NormalizedItem[] = [];
    for (const e of feed.entries) {
      const id = arxivId(e.id ?? e.link ?? "");
      if (!id || !e.title) continue;
      items.push({
        externalId: `arxiv:${id}`,
        url: `https://arxiv.org/abs/${id}`,
        title: e.title.replace(/\s+/g, " "),
        author: e.author,
        publishedRaw: e.published,
        content: e.content,
      });
    }
    return { notModified: false, items };
  },
};
