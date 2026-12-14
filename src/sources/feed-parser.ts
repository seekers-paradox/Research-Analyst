import { XMLParser } from "fast-xml-parser";
import { htmlToText } from "../lib/text";

/** One entry of an RSS 2.0, RSS 1.0 (RDF) or Atom feed, before normalisation. */
export interface FeedEntry {
  id: string | null;
  link: string | null;
  title: string;
  author: string | null;
  published: string | null;
  /** Plain-text body: full content if present, otherwise summary/description. */
  content: string;
}

export interface ParsedFeed {
  format: "rss" | "atom" | "rdf";
  title: string | null;
  entries: FeedEntry[];
}

const parser = new XMLParser({
  ignoreAttributes: false,
  attributeNamePrefix: "@_",
  removeNSPrefix: true,
  textNodeName: "#text",
  parseTagValue: false,
  trimValues: true,
  processEntities: true,
  htmlEntities: true,
  isArray: (name) => ["item", "entry", "link", "author", "category"].includes(name),
});

type Node = unknown;

/** Extracts text from a node that may be a string, a {#text} object, or an array of either. */
function text(node: Node): string {
  if (node === null || node === undefined) return "";
  if (typeof node === "string") return node;
  if (typeof node === "number" || typeof node === "boolean") return String(node);
  if (Array.isArray(node)) return node.map(text).filter(Boolean).join(", ");
  if (typeof node === "object") {
    const o = node as Record<string, unknown>;
    if ("#text" in o) return text(o["#text"]);
    if ("name" in o) return text(o["name"]); // Atom <author><name>
  }
  return "";
}

function first<T>(v: T | T[] | undefined): T | undefined {
  return Array.isArray(v) ? v[0] : v;
}

function atomLink(links: Node): string | null {
  if (!Array.isArray(links)) return null;
  const objs = links.filter((l): l is Record<string, string> => typeof l === "object" && l !== null);
  const alt = objs.find((l) => !l["@_rel"] || l["@_rel"] === "alternate") ?? objs[0];
  return alt?.["@_href"] ?? null;
}

function rssLink(links: Node): string | null {
  if (!Array.isArray(links)) return null;
  for (const l of links) {
    if (typeof l === "string" && l.trim()) return l.trim();
    if (l && typeof l === "object") {
      const o = l as Record<string, string>;
      if (o["#text"]) return o["#text"].trim();
      if (o["@_href"] && (!o["@_rel"] || o["@_rel"] === "alternate")) return o["@_href"];
    }
  }
  return null;
}

function body(...candidates: Node[]): string {
  for (const c of candidates) {
    const t = text(c);
    if (t.trim()) return htmlToText(t);
  }
  return "";
}

export function parseFeed(xml: string): ParsedFeed {
  let doc: Record<string, any>;
  try {
    doc = parser.parse(xml);
  } catch (err) {
    throw new Error(`invalid XML: ${err instanceof Error ? err.message : String(err)}`);
  }

  if (doc.rss?.channel) {
    const ch = first(doc.rss.channel) as Record<string, any>;
    const items: any[] = ch.item ?? [];
    return {
      format: "rss",
      title: text(ch.title) || null,
      entries: items.map((it) => ({
        id: text(it.guid) || null,
        link: rssLink(it.link),
        title: htmlToText(text(it.title)),
        author: text(it.creator) || text(it.author) || null,
        published: text(it.pubDate) || text(it.date) || text(it.published) || null,
        content: body(it.encoded, it.description, it.summary),
      })),
    };
  }

  if (doc.feed) {
    const feed = doc.feed as Record<string, any>;
    const entries: any[] = feed.entry ?? [];
    return {
      format: "atom",
      title: text(feed.title) || null,
      entries: entries.map((e) => ({
        id: text(e.id) || null,
        link: atomLink(e.link),
        title: htmlToText(text(e.title)),
        author: Array.isArray(e.author) ? e.author.map(text).filter(Boolean).join(", ") || null : null,
        published: text(e.published) || text(e.updated) || null,
        content: body(e.content, e.summary),
      })),
    };
  }

  if (doc.RDF) {
    const rdf = doc.RDF as Record<string, any>;
    const items: any[] = rdf.item ?? [];
    return {
      format: "rdf",
      title: text(first(rdf.channel)?.title) || null,
      entries: items.map((it) => ({
        id: text(it["@_about"]) || null,
        link: rssLink(it.link),
        title: htmlToText(text(it.title)),
        author: text(it.creator) || null,
        published: text(it.date) || null,
        content: body(it.encoded, it.description),
      })),
    };
  }

  throw new Error("unrecognised feed format (expected RSS, Atom or RDF)");
}
