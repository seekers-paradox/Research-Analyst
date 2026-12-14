import { z } from "zod";
import { PermanentError } from "../../lib/errors";
import { HttpError, httpGet } from "../../lib/http";
import type { Connector, FetchContext, NormalizedItem } from "../types";

function githubHeaders(ctx: FetchContext): Record<string, string> {
  const h: Record<string, string> = {
    accept: "application/vnd.github+json",
    "x-github-api-version": "2022-11-28",
  };
  if (ctx.githubToken) h.authorization = `Bearer ${ctx.githubToken}`;
  return h;
}

const RepoSchema = z.object({
  id: z.number(),
  full_name: z.string(),
  html_url: z.string(),
  description: z.string().nullish(),
  stargazers_count: z.number(),
  forks_count: z.number(),
  language: z.string().nullish(),
  topics: z.array(z.string()).nullish(),
  created_at: z.string(),
  owner: z.object({ login: z.string() }),
});
const SearchSchema = z.object({ items: z.array(z.unknown()) });

/**
 * "Trending" substitute using the official search API (GitHub Trending has no API):
 * recently created repositories ranked by stars.
 * Source URL: https://api.github.com/search/repositories
 * Config: { query?: string, minStars?: number = 50, createdWithinDays?: number = 7, perPage?: number = 30 }
 */
export const githubSearchConnector: Connector = {
  type: "github_search",
  async fetch(source, config, ctx) {
    const minStars = typeof config.minStars === "number" ? config.minStars : 50;
    const days = typeof config.createdWithinDays === "number" ? config.createdWithinDays : 7;
    const perPage = typeof config.perPage === "number" ? config.perPage : 30;
    const extra = typeof config.query === "string" ? config.query.trim() : "";
    const since = new Date(ctx.now.getTime() - days * 86400_000).toISOString().slice(0, 10);

    const url = new URL(source.url);
    url.searchParams.set("q", [`created:>${since}`, `stars:>=${minStars}`, extra].filter(Boolean).join(" "));
    url.searchParams.set("sort", "stars");
    url.searchParams.set("order", "desc");
    url.searchParams.set("per_page", String(perPage));

    const res = await httpGet(url.toString(), { userAgent: ctx.userAgent, headers: githubHeaders(ctx) });
    const parsed = SearchSchema.parse(JSON.parse(res.body));
    const items: NormalizedItem[] = [];
    for (const raw of parsed.items) {
      const r = RepoSchema.safeParse(raw);
      if (!r.success) continue;
      const repo = r.data;
      const lines = [
        repo.description ?? "",
        repo.language ? `Language: ${repo.language}` : "",
        repo.topics?.length ? `Topics: ${repo.topics.join(", ")}` : "",
      ].filter(Boolean);
      items.push({
        externalId: `gh-repo:${repo.id}`,
        url: repo.html_url,
        title: repo.description ? `${repo.full_name}: ${repo.description}` : repo.full_name,
        author: repo.owner.login,
        publishedRaw: repo.created_at,
        content: lines.join("\n"),
        metrics: { gh_stars: repo.stargazers_count, gh_forks: repo.forks_count },
      });
    }
    return { notModified: false, items };
  },
};

const ReleaseSchema = z.object({
  id: z.number(),
  html_url: z.string(),
  tag_name: z.string(),
  name: z.string().nullish(),
  body: z.string().nullish(),
  draft: z.boolean(),
  prerelease: z.boolean(),
  published_at: z.string().nullish(),
  author: z.object({ login: z.string() }).nullish(),
});

/**
 * Releases for a configurable watchlist of repositories.
 * Source URL: https://api.github.com
 * Config: { repos: string[] ("owner/name"), includePrereleases?: boolean = false, perRepo?: number = 5 }
 * Fails only if every repository fails; partial failures are reported via `errors`.
 */
export const githubReleasesConnector: Connector = {
  type: "github_releases",
  async fetch(source, config, ctx) {
    const repos = Array.isArray(config.repos) ? config.repos.filter((r): r is string => typeof r === "string" && /^[\w.-]+\/[\w.-]+$/.test(r)) : [];
    if (!repos.length) throw new PermanentError("github_releases source has no valid `repos` configured");
    const includePre = config.includePrereleases === true;
    const perRepo = typeof config.perRepo === "number" ? config.perRepo : 5;

    const items: NormalizedItem[] = [];
    const errors: string[] = [];
    for (const repo of repos) {
      try {
        const res = await httpGet(`${source.url.replace(/\/$/, "")}/repos/${repo}/releases?per_page=${perRepo}`, {
          userAgent: ctx.userAgent,
          headers: githubHeaders(ctx),
        });
        const list = z.array(z.unknown()).parse(JSON.parse(res.body));
        for (const raw of list) {
          const r = ReleaseSchema.safeParse(raw);
          if (!r.success || r.data.draft || (r.data.prerelease && !includePre)) continue;
          const rel = r.data;
          items.push({
            externalId: `gh-release:${repo}@${rel.id}`,
            url: rel.html_url,
            title: `${repo} ${rel.name?.trim() || rel.tag_name}`,
            author: rel.author?.login ?? null,
            publishedRaw: rel.published_at ?? null,
            content: rel.body ?? "",
          });
        }
      } catch (err) {
        // Rate limits apply to the whole source: stop and let the queue retry later.
        if (err instanceof HttpError && (err.status === 403 || err.status === 429)) throw err;
        errors.push(`${repo}: ${err instanceof Error ? err.message : String(err)}`);
      }
    }
    if (errors.length === repos.length) throw new Error(`all repositories failed: ${errors.join("; ")}`);
    return { notModified: false, items, errors };
  },
};
