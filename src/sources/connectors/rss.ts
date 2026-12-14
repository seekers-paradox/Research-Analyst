import { httpGet } from "../../lib/http";
import { isHttpUrl } from "../../lib/url";
import { parseFeed } from "../feed-parser";
import type { Connector, NormalizedItem } from "../types";

/** Generic RSS 2.0 / RSS 1.0 / Atom connector. Works for most blogs and changelogs. */
export const rssConnector: Connector = {
  type: "rss",
  async fetch(source, config, ctx) {
    const res = await httpGet(source.url, {
      userAgent: ctx.userAgent,
      etag: ctx.etag,
      lastModified: ctx.lastModified,
      headers: { accept: "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5" },
    });
    if (res.notModified) return { notModified: true, items: [] };

    const feed = parseFeed(res.body);
    const maxItems = typeof config.maxItems === "number" ? config.maxItems : 50;
    const items: NormalizedItem[] = [];
    for (const e of feed.entries.slice(0, maxItems)) {
      const link = e.link && isHttpUrl(e.link) ? e.link : e.id && isHttpUrl(e.id) ? e.id : null;
      if (!link || !e.title) continue; // nothing we can attribute
      items.push({
        externalId: e.id || link,
        url: link,
        title: e.title,
        author: e.author,
        publishedRaw: e.published,
        content: e.content,
      });
    }
    return { notModified: false, items, etag: res.etag, lastModified: res.lastModified };
  },
};
