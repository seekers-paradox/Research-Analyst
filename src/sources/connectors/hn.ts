import { z } from "zod";
import { httpGet } from "../../lib/http";
import { htmlToText } from "../../lib/text";
import type { Connector, NormalizedItem } from "../types";

const HitSchema = z.object({
  objectID: z.string(),
  title: z.string().nullish(),
  url: z.string().nullish(),
  author: z.string().nullish(),
  created_at: z.string().nullish(),
  points: z.number().nullish(),
  num_comments: z.number().nullish(),
  story_text: z.string().nullish(),
});
const ResponseSchema = z.object({ hits: z.array(z.unknown()) });

/**
 * Hacker News via the Algolia HN Search API (https://hn.algolia.com/api).
 * Source URL: https://hn.algolia.com/api/v1/search_by_date
 * Config: { minPoints?: number = 100, lookbackHours?: number = 48, tags?: string = "story" }
 *
 * Stories are re-seen on every poll while inside the lookback window, so their
 * points/comments metrics stay fresh. Linked articles keep the article URL as
 * the item URL (for cross-source dedupe) and the HN thread as discussionUrl.
 */
export const hnConnector: Connector = {
  type: "hn",
  async fetch(source, config, ctx) {
    const minPoints = typeof config.minPoints === "number" ? config.minPoints : 100;
    const lookbackHours = typeof config.lookbackHours === "number" ? config.lookbackHours : 48;
    const tags = typeof config.tags === "string" ? config.tags : "story";
    const since = Math.floor(ctx.now.getTime() / 1000) - lookbackHours * 3600;

    const url = new URL(source.url);
    url.searchParams.set("tags", tags);
    url.searchParams.set("numericFilters", `points>=${minPoints},created_at_i>${since}`);
    url.searchParams.set("hitsPerPage", "100");

    const res = await httpGet(url.toString(), { userAgent: ctx.userAgent, headers: { accept: "application/json" } });
    const parsed = ResponseSchema.parse(JSON.parse(res.body));

    const items: NormalizedItem[] = [];
    for (const raw of parsed.hits) {
      const hit = HitSchema.safeParse(raw);
      if (!hit.success || !hit.data.title) continue;
      const h = hit.data;
      const thread = `https://news.ycombinator.com/item?id=${h.objectID}`;
      items.push({
        externalId: `hn:${h.objectID}`,
        url: h.url || thread,
        title: h.title!,
        author: h.author ?? null,
        publishedRaw: h.created_at ?? null,
        content: h.story_text ? htmlToText(h.story_text) : "",
        metrics: { hn_points: h.points ?? 0, hn_comments: h.num_comments ?? 0 },
        discussionUrl: thread,
      });
    }
    return { notModified: false, items };
  },
};
