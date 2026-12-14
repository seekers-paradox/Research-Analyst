import type { Context, Hono } from "hono";
import { secureHeaders } from "hono/secure-headers";
import { z } from "zod";
import {
  getDiscovery,
  listDiscoveries,
  listOpportunities,
  radarStats,
  removeBookmark,
  setBookmark,
  topicSignals,
  type DiscoveryListQuery,
  type DiscoverySummary,
} from "../db/discoveries";
import type { Env } from "../env";
import { CSS, JS } from "./assets";
import { CATEGORY_LABELS, type PageContext } from "./components";
import { getBriefing, listBriefings } from "../briefing/store";
import { briefingDate } from "../briefing/select";
import { BriefingArchivePage, BriefingPage } from "./briefing-pages";
import { DetailPage, ListPage, NotFoundPage, OpportunitiesPage, RadarPage, TrendsPage } from "./pages";

type AppEnv = { Bindings: Env };

const PAGE_SIZE = 20;
/** At most this many items from one organisation on the Daily Radar, so one launch day can't flood it. */
export const RADAR_PER_ORG_CAP = 2;
const RADAR_SIZE = 12;

const PageQuery = z.object({
  page: z.coerce.number().int().min(1).max(500).catch(1).default(1),
  category: z
    .string()
    .optional()
    .transform((v) => (v && v in CATEGORY_LABELS ? v : undefined)),
});

function ctxOf(c: Context<AppEnv>): PageContext {
  return { timeZone: c.env.DISPLAY_TIMEZONE || "Asia/Kolkata", now: new Date() };
}

function baseQuery(over: Partial<DiscoveryListQuery>): DiscoveryListQuery {
  return { sort: "score", limit: PAGE_SIZE, offset: 0, ...over };
}

/** Keeps the highest-scored items while capping how many come from one organisation. */
export function diversify(items: DiscoverySummary[], perOrg: number, size: number): DiscoverySummary[] {
  const counts = new Map<string, number>();
  const out: DiscoverySummary[] = [];
  for (const d of items) {
    const key = (d.organization ?? d.source).toLowerCase();
    const n = counts.get(key) ?? 0;
    if (n >= perOrg) continue;
    counts.set(key, n + 1);
    out.push(d);
    if (out.length >= size) break;
  }
  return out;
}

function moreHref(path: string, page: number, got: number, extra: Record<string, string | undefined> = {}): string | null {
  if (got < PAGE_SIZE) return null;
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(extra)) if (v) q.set(k, v);
  q.set("page", String(page + 1));
  return `${path}?${q}`;
}

/** Bookmark writes: same-origin JSON only (cross-site requests need a CORS preflight we never grant). */
function sameOrigin(c: Context<AppEnv>): boolean {
  const origin = c.req.header("origin");
  return !origin || origin === new URL(c.req.url).origin;
}

export function registerWebRoutes(app: Hono<AppEnv>) {
  app.use(
    "*",
    secureHeaders({
      contentSecurityPolicy: {
        defaultSrc: ["'self'"],
        scriptSrc: ["'self'"],
        styleSrc: ["'self'"],
        imgSrc: ["'self'", "data:"],
        connectSrc: ["'self'"],
        frameAncestors: ["'none'"],
        baseUri: ["'none'"],
        formAction: ["'self'"],
      },
      referrerPolicy: "strict-origin-when-cross-origin",
    }),
  );

  app.get("/assets/app.css", (c) => c.body(CSS, 200, { "content-type": "text/css; charset=utf-8", "cache-control": "public, max-age=3600" }));
  app.get("/assets/app.js", (c) => c.body(JS, 200, { "content-type": "text/javascript; charset=utf-8", "cache-control": "public, max-age=3600" }));

  // ── Daily Radar ──
  app.get("/", async (c) => {
    const ctx = ctxOf(c);
    const db = c.env.DB;
    const now = ctx.now;
    let windowHours = 24;
    let pool = await listDiscoveries(db, baseQuery({ since: new Date(now.getTime() - 24 * 3600_000).toISOString(), limit: 60 }));
    if (!pool.length) {
      windowHours = 72;
      pool = await listDiscoveries(db, baseQuery({ since: new Date(now.getTime() - 72 * 3600_000).toISOString(), limit: 60 }));
    }
    const today = briefingDate(now, ctx.timeZone);
    const [stats, opportunities, signals, breakthroughs, briefing] = await Promise.all([
      radarStats(db, now),
      listOpportunities(db, { limit: 4, offset: 0 }),
      topicSignals(db, 14, now),
      listDiscoveries(db, baseQuery({ breakthrough: "true", since: new Date(now.getTime() - 30 * 86400_000).toISOString(), sort: "recent", limit: 4 })),
      db.prepare("SELECT date, status, item_count AS itemCount FROM briefings WHERE date = ?").bind(today).first<{ date: string; status: string; itemCount: number }>(),
    ]);
    return c.html(
      <RadarPage ctx={ctx} items={diversify(pool, RADAR_PER_ORG_CAP, RADAR_SIZE)} windowHours={windowHours} stats={stats} opportunities={opportunities} signals={signals} breakthroughs={breakthroughs} briefing={briefing} />,
    );
  });

  // ── List pages ──
  const lists: {
    path: string;
    title: string;
    lede: string;
    query: Partial<DiscoveryListQuery>;
    filter: boolean;
    emptyTitle: string;
    emptyBody: string;
  }[] = [
    {
      path: "/breakthroughs",
      title: "Breakthroughs",
      lede: "Developments that introduce a genuinely new capability: high novelty and high technical significance, at medium or high confidence, with a verified source statement.",
      query: { breakthrough: "true", sort: "recent" },
      filter: true,
      emptyTitle: "No breakthroughs yet",
      emptyBody: "The bar is deliberately high. Most weeks will have few or none.",
    },
    {
      path: "/open-source",
      title: "Open Source Watch",
      lede: "Fast-rising repositories and notable releases from the projects on the watchlist.",
      query: { sourceType: "github_search,github_releases", sort: "recent" },
      filter: false,
      emptyTitle: "Nothing from GitHub yet",
      emptyBody: "Repositories and releases appear here once they pass analysis.",
    },
    {
      path: "/research",
      title: "Research Watch",
      lede: "Papers from arXiv, explained in plain language with what they make possible.",
      query: { sourceType: "arxiv", sort: "score" },
      filter: false,
      emptyTitle: "No papers analysed yet",
      emptyBody: "Papers appear here once they pass triage and analysis.",
    },
    {
      path: "/cloudflare",
      title: "Cloudflare Watch",
      lede: "Developments that matter for building on Cloudflare: Workers, storage, AI, networking.",
      query: { cloudflare: "true", sort: "recent" },
      filter: false,
      emptyTitle: "No Cloudflare developments yet",
      emptyBody: "Items from the Cloudflare blog and changelog, or tagged as Cloudflare-related, appear here.",
    },
    {
      path: "/saved",
      title: "Saved",
      lede: "Discoveries you bookmarked, newest first.",
      query: { saved: "true" },
      filter: false,
      emptyTitle: "Nothing saved yet",
      emptyBody: "Use the Save button on any discovery to keep it here.",
    },
  ];
  for (const l of lists) {
    app.get(l.path, async (c) => {
      const q = PageQuery.parse(c.req.query());
      const items = await listDiscoveries(c.env.DB, baseQuery({ ...l.query, category: l.filter ? q.category : undefined, offset: (q.page - 1) * PAGE_SIZE }));
      return c.html(
        <ListPage
          ctx={ctxOf(c)}
          path={l.path}
          title={l.title}
          lede={l.lede}
          items={items}
          moreHref={moreHref(l.path, q.page, items.length, { category: l.filter ? q.category : undefined })}
          filter={l.filter ? { base: l.path, active: q.category } : undefined}
          emptyTitle={l.emptyTitle}
          emptyBody={l.emptyBody}
        />,
      );
    });
  }

  app.get("/topics/:tag", async (c) => {
    const tag = decodeURIComponent(c.req.param("tag")).toLowerCase().slice(0, 40);
    const q = PageQuery.parse(c.req.query());
    const items = await listDiscoveries(c.env.DB, baseQuery({ tag, sort: "recent", offset: (q.page - 1) * PAGE_SIZE }));
    const path = `/topics/${encodeURIComponent(tag)}`;
    return c.html(
      <ListPage
        ctx={ctxOf(c)}
        path={path}
        title={`Topic: ${tag}`}
        lede="All discoveries tagged with this topic, newest first."
        items={items}
        moreHref={moreHref(path, q.page, items.length)}
        emptyTitle="No discoveries with this topic"
        emptyBody="Try another topic."
      />,
    );
  });

  app.get("/opportunities", async (c) => {
    const q = z
      .object({
        page: z.coerce.number().int().min(1).max(500).catch(1).default(1),
        difficulty: z.enum(["S", "M", "L"]).optional().catch(undefined),
        type: z.enum(["replace_service", "automate_workflow", "reduce_cost", "new_product", "combination"]).optional().catch(undefined),
      })
      .parse(c.req.query());
    const items = await listOpportunities(c.env.DB, { difficulty: q.difficulty, type: q.type, limit: PAGE_SIZE, offset: (q.page - 1) * PAGE_SIZE });
    return c.html(
      <OpportunitiesPage ctx={ctxOf(c)} items={items} difficulty={q.difficulty} type={q.type} moreHref={moreHref("/opportunities", q.page, items.length, { difficulty: q.difficulty, type: q.type })} />,
    );
  });

  // ── Daily Briefing ──
  app.get("/briefings", async (c) => {
    const { page } = PageQuery.parse(c.req.query());
    const rows = await listBriefings(c.env.DB, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE);
    const moreHref = rows.length > PAGE_SIZE ? `/briefings?page=${page + 1}` : null;
    return c.html(<BriefingArchivePage ctx={ctxOf(c)} rows={rows.slice(0, PAGE_SIZE)} moreHref={moreHref} />);
  });

  app.get("/briefings/:date{\\d{4}-\\d{2}-\\d{2}}", async (c) => {
    const b = await getBriefing(c.env.DB, c.req.param("date"));
    if (!b) return htmlNotFound(c);
    return c.html(<BriefingPage ctx={ctxOf(c)} b={b} />);
  });

  app.get("/trends", async (c) => c.html(<TrendsPage ctx={ctxOf(c)} signals={await topicSignals(c.env.DB, 21)} />));

  app.get("/d/:slug", async (c) => {
    const d = await getDiscovery(c.env.DB, c.req.param("slug").slice(0, 120));
    if (!d) return c.html(<NotFoundPage ctx={ctxOf(c)} path={c.req.path} />, 404);
    return c.html(<DetailPage ctx={ctxOf(c)} d={d} />);
  });

  // ── Bookmarks API ──
  const slugParam = z.string().min(1).max(120).regex(/^[a-z0-9-]+$/);
  const NoteBody = z.object({ note: z.string().trim().max(2000).nullable().optional() }).strict();

  app.get("/api/bookmarks", async (c) => c.json({ bookmarks: await listDiscoveries(c.env.DB, baseQuery({ saved: "true", limit: 100 })) }));

  app.put("/api/bookmarks/:slug", async (c) => {
    if (!sameOrigin(c)) return c.json({ error: "forbidden" }, 403);
    if (!(c.req.header("content-type") ?? "").includes("application/json")) return c.json({ error: "unsupported_media_type" }, 415);
    const slug = slugParam.safeParse(c.req.param("slug"));
    let body: unknown;
    try {
      body = await c.req.json();
    } catch {
      return c.json({ error: "invalid_request", message: "body must be JSON" }, 400);
    }
    const b = NoteBody.safeParse(body);
    if (!slug.success || !b.success) return c.json({ error: "invalid_request" }, 400);
    return (await setBookmark(c.env.DB, slug.data, b.data.note || null)) ? c.json({ saved: true }) : c.json({ error: "not_found" }, 404);
  });

  app.delete("/api/bookmarks/:slug", async (c) => {
    if (!sameOrigin(c)) return c.json({ error: "forbidden" }, 403);
    const slug = slugParam.safeParse(c.req.param("slug"));
    if (!slug.success) return c.json({ error: "invalid_request" }, 400);
    await removeBookmark(c.env.DB, slug.data);
    return c.json({ saved: false });
  });
}

export function htmlNotFound(c: Context<AppEnv>) {
  return c.html(<NotFoundPage ctx={ctxOf(c)} path={c.req.path} />, 404);
}
