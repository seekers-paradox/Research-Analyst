import type { Child, FC, PropsWithChildren } from "hono/jsx";
import type { DiscoveryDetail, DiscoverySummary, OpportunityRow } from "../db/discoveries";
import { isHttpUrl } from "../lib/url";

export const NAV = [
  { href: "/", label: "Daily Radar" },
  { href: "/briefings", label: "Daily Briefing" },
  { href: "/breakthroughs", label: "Breakthroughs" },
  { href: "/trends", label: "Emerging Trends" },
  { href: "/opportunities", label: "Build Opportunities" },
  { href: "/open-source", label: "Open Source Watch" },
  { href: "/research", label: "Research Watch" },
  { href: "/cloudflare", label: "Cloudflare Watch" },
  { href: "/saved", label: "Saved" },
] as const;

export const CATEGORY_LABELS: Record<string, string> = {
  ai_models: "AI models",
  ai_agents: "AI agents",
  developer_tools: "Developer tools",
  infrastructure: "Infrastructure",
  research: "Research",
  security: "Security",
  data: "Data",
  other: "Other",
};

export const DIMENSION_LABELS: Record<string, string> = {
  novelty: "Novelty",
  technical_significance: "Technical significance",
  practical_usefulness: "Practical usefulness",
  adoption: "Developer adoption",
  potential_impact: "Potential impact",
  emerging_relevance: "Emerging-tech relevance",
};

export const OPPORTUNITY_LABELS: Record<string, string> = {
  replace_service: "Replace an expensive service",
  automate_workflow: "Automate a manual workflow",
  reduce_cost: "Reduce infrastructure cost",
  new_product: "Newly practical product",
  combination: "Combine technologies",
};

export const DIFFICULTY_LABELS: Record<string, string> = { S: "Small (days)", M: "Medium (weeks)", L: "Large (months)" };

export interface PageContext {
  timeZone: string;
  now: Date;
}

export function formatDate(iso: string | null | undefined, ctx: PageContext, withTime = false): string {
  if (!iso) return "date unknown";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "date unknown";
  const sameYear = d.getUTCFullYear() === ctx.now.getUTCFullYear();
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: ctx.timeZone,
    day: "numeric",
    month: "short",
    year: sameYear ? undefined : "numeric",
    hour: withTime ? "numeric" : undefined,
    minute: withTime ? "2-digit" : undefined,
  }).format(d);
}

/** Only render http(s) links from external data. */
export const ExtLink: FC<PropsWithChildren<{ href: string }>> = ({ href, children }) =>
  isHttpUrl(href) ? (
    <a href={href} rel="noopener noreferrer nofollow" target="_blank">
      {children}
    </a>
  ) : (
    <span>{children}</span>
  );

export const Layout: FC<PropsWithChildren<{ title: string; path: string; ctx: PageContext }>> = ({ title, path, ctx, children }) => (
  <html lang="en">
    <head>
      <meta charset="utf-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>{title === "Daily Radar" ? "Daily Frontier Radar" : `${title} · Daily Frontier Radar`}</title>
      <meta name="robots" content="noindex" />
      <link rel="stylesheet" href="/assets/app.css" />
      <script src="/assets/app.js" defer></script>
    </head>
    <body>
      <a class="skip" href="#content">
        Skip to content
      </a>
      <header class="topbar">
        <div class="topbar-inner">
          <div class="brand">
            <a href="/">
              <span class="dot" aria-hidden="true"></span>Daily Frontier Radar
            </a>
            <span class="today">{new Intl.DateTimeFormat("en-IN", { timeZone: ctx.timeZone, weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(ctx.now)}</span>
          </div>
          <nav class="nav" aria-label="Sections">
            {NAV.map((n) => (
              <a href={n.href} aria-current={n.href === path || (n.href !== "/" && path.startsWith(n.href)) ? "page" : undefined}>
                {n.label}
              </a>
            ))}
          </nav>
        </div>
      </header>
      <main id="content">{children}</main>
      <footer class="footer">
        Every claim links to its source. Statements without a verified quote are marked as analysis. · <a href="/health">System status</a>
      </footer>
    </body>
  </html>
);

export const PageHead: FC<{ title: string; lede?: Child }> = ({ title, lede }) => (
  <div class="page-head">
    <h1>{title}</h1>
    {lede ? <p class="lede">{lede}</p> : null}
  </div>
);

export const Empty: FC<PropsWithChildren<{ title: string }>> = ({ title, children }) => (
  <div class="empty">
    <h2>{title}</h2>
    <div>{children}</div>
  </div>
);

export function scoreTier(score: number): "high" | "mid" | "low" {
  return score >= 7.5 ? "high" : score >= 6 ? "mid" : "low";
}

export const ScoreTile: FC<{ score: number }> = ({ score }) => (
  <div class={`score ${scoreTier(score)}`} title={`Composite score ${score.toFixed(1)} / 10`} aria-label={`Score ${score.toFixed(1)} out of 10`}>
    <div>
      {score.toFixed(1)}
      <small>score</small>
    </div>
  </div>
);

export const SaveButton: FC<{ slug: string; saved: boolean }> = ({ slug, saved }) => (
  <button type="button" class="save" data-slug={slug} aria-pressed={saved ? "true" : "false"}>
    {saved ? "Saved" : "Save"}
  </button>
);

export const Badges: FC<{ breakthrough: boolean; cloudflare: boolean; confidence: string }> = ({ breakthrough, cloudflare, confidence }) => (
  <>
    {breakthrough ? <span class="badge bt">Breakthrough</span> : null}
    {cloudflare ? <span class="badge cf">Cloudflare</span> : null}
    {confidence === "low" ? (
      <span class="badge low" title="The source gave limited detail; treat this analysis with care">
        Low confidence
      </span>
    ) : null}
  </>
);

export const DiscoveryCard: FC<{ d: DiscoverySummary; ctx: PageContext }> = ({ d, ctx }) => (
  <article class="card">
    <ScoreTile score={d.score} />
    <div>
      <h2>
        <a href={`/d/${d.slug}`}>{d.title}</a>
      </h2>
      <div class="meta">
        {d.organization ? <span>{d.organization}</span> : null}
        <span>{d.sourceName}</span>
        <span>{formatDate(d.publishedAt, ctx)}</span>
        <span>{CATEGORY_LABELS[d.category] ?? d.category}</span>
        <Badges breakthrough={d.breakthrough} cloudflare={d.cloudflare} confidence={d.confidence} />
      </div>
      <p class="summary">{d.whatHappened}</p>
      <p class="why">
        <b>Why it matters:</b> {d.whyItMatters}
      </p>
      {d.tags.length ? (
        <div class="tags">
          {d.tags.slice(0, 6).map((t) => (
            <a class="tag" href={`/topics/${encodeURIComponent(t)}`}>
              {t}
            </a>
          ))}
        </div>
      ) : null}
    </div>
    <div class="actions">
      <SaveButton slug={d.slug} saved={d.saved} />
    </div>
  </article>
);

export const DiscoveryList: FC<{ items: DiscoverySummary[]; ctx: PageContext; moreHref?: string | null }> = ({ items, ctx, moreHref }) => (
  <>
    <div class="list">
      {items.map((d) => (
        <DiscoveryCard d={d} ctx={ctx} />
      ))}
    </div>
    {moreHref ? (
      <a class="more" href={moreHref}>
        Show more
      </a>
    ) : null}
  </>
);

export const CategoryFilter: FC<{ base: string; active?: string; extra?: string }> = ({ base, active, extra }) => (
  <nav class="filters" aria-label="Filter by category">
    <a class="chip" href={base + (extra ? `?${extra}` : "")} aria-current={!active ? "true" : undefined}>
      All
    </a>
    {Object.entries(CATEGORY_LABELS).map(([k, label]) => (
      <a class="chip" href={`${base}?category=${k}${extra ? `&${extra}` : ""}`} aria-current={active === k ? "true" : undefined}>
        {label}
      </a>
    ))}
  </nav>
);

export const OpportunityCard: FC<{ o: Pick<OpportunityRow, "title" | "type" | "problem" | "targetUser" | "solution" | "technologies" | "mvpScope" | "difficulty" | "limitations"> & { discoverySlug?: string; discoveryTitle?: string } }> = ({ o }) => (
  <article class="opp">
    <div class="meta">
      <span class="badge inf">{OPPORTUNITY_LABELS[o.type] ?? o.type}</span>
      <span>Difficulty: {DIFFICULTY_LABELS[o.difficulty] ?? o.difficulty}</span>
    </div>
    <h2>{o.title}</h2>
    <dl>
      <dt>Problem</dt>
      <dd>{o.problem}</dd>
      <dt>For</dt>
      <dd>{o.targetUser}</dd>
      <dt>Solution</dt>
      <dd>{o.solution}</dd>
      <dt>MVP scope</dt>
      <dd>{o.mvpScope}</dd>
      <dt>Technologies</dt>
      <dd>{o.technologies.join(", ") || "—"}</dd>
      <dt>Limitations</dt>
      <dd>{o.limitations}</dd>
      {o.discoverySlug ? (
        <>
          <dt>Based on</dt>
          <dd>
            <a href={`/d/${o.discoverySlug}`}>{o.discoveryTitle}</a>
          </dd>
        </>
      ) : null}
    </dl>
  </article>
);

export const ScoreBars: FC<{ d: DiscoveryDetail }> = ({ d }) => {
  const order = ["novelty", "technical_significance", "practical_usefulness", "potential_impact", "emerging_relevance", "adoption"];
  const scores = [...d.scores].sort((a, b) => order.indexOf(String(a.dimension)) - order.indexOf(String(b.dimension)));
  return (
    <div class="bars">
      {scores.map((s) => {
        const v = Number(s.value);
        const method = String(s.method);
        return (
          <details class="bar">
            <summary>
              <div class="row">
                <span>
                  {DIMENSION_LABELS[String(s.dimension)] ?? String(s.dimension)}
                  <span class="method">{method === "computed" ? "from data" : method === "llm+computed" ? "AI + data" : "AI judgement"}</span>
                </span>
                <span class="v">{v.toFixed(1)}</span>
              </div>
              <div class="track" role="img" aria-label={`${v.toFixed(1)} out of 10`}>
                <div class={`fill w${Math.round(Math.max(0, Math.min(10, v)) * 2) * 5}${method === "computed" ? " computed" : ""}`}></div>
              </div>
            </summary>
            <p class="why">{String(s.rationale)}</p>
          </details>
        );
      })}
    </div>
  );
};
