import type { Child, FC } from "hono/jsx";
import { BriefingBanner } from "./briefing-pages";
import type { DiscoveryDetail, DiscoverySummary, OpportunityRow, RadarStats, TopicSignal } from "../db/discoveries";
import {
  Badges,
  CATEGORY_LABELS,
  CategoryFilter,
  DIFFICULTY_LABELS,
  DiscoveryList,
  Empty,
  ExtLink,
  formatDate,
  Layout,
  OPPORTUNITY_LABELS,
  OpportunityCard,
  PageHead,
  SaveButton,
  ScoreBars,
  ScoreTile,
  type PageContext,
} from "./components";

type Claim = DiscoveryDetail["claims"][number];

// ── Daily Radar ─────────────────────────────────────────────────────────────

export const RadarPage: FC<{
  ctx: PageContext;
  items: DiscoverySummary[];
  windowHours: number;
  stats: RadarStats;
  opportunities: OpportunityRow[];
  signals: TopicSignal[];
  breakthroughs: DiscoverySummary[];
  briefing?: { date: string; status: string; itemCount: number } | null;
}> = ({ ctx, items, windowHours, stats, opportunities, signals, breakthroughs, briefing }) => (
  <Layout title="Daily Radar" path="/" ctx={ctx}>
    <PageHead title="Daily Radar" lede="The most important developments from the last 24 hours, ranked by novelty and technical substance rather than popularity." />
    <div class="stats">
      <Stat n={stats.collected24h} l="items collected (24 h)" />
      <Stat n={stats.analyzed24h} l="analysed (24 h)" />
      <Stat n={stats.discoveries24h} l="discoveries published (24 h)" />
      <Stat n={stats.breakthroughs30d} l="breakthroughs (30 days)" />
    </div>
    <div class="grid">
      <section aria-label="Top discoveries">
        <BriefingBanner b={briefing ?? null} />
        {windowHours > 24 && items.length ? (
          <p class="notice">Nothing meaningful was analysed in the last 24 hours, so this shows the last {windowHours / 24} days.</p>
        ) : null}
        {items.length ? (
          <DiscoveryList items={items} ctx={ctx} />
        ) : (
          <Empty title="No discoveries yet">
            Nothing has passed analysis in the last few days. That can simply mean a quiet period — the radar does not pad the feed. Check <a href="/health">system status</a> if you expected
            results.
          </Empty>
        )}
      </section>
      <aside>
        {breakthroughs.length ? (
          <div class="panel">
            <h3>Recent breakthroughs</h3>
            <ul>
              {breakthroughs.map((b) => (
                <li>
                  <a href={`/d/${b.slug}`}>{b.title}</a>
                  <div class="sub">{formatDate(b.publishedAt, ctx)}</div>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <div class="panel">
          <h3>Build ideas</h3>
          {opportunities.length ? (
            <ul>
              {opportunities.map((o) => (
                <li>
                  <a href={`/d/${o.discoverySlug}`}>{o.title}</a>
                  <div class="sub">
                    {OPPORTUNITY_LABELS[o.type] ?? o.type} · {DIFFICULTY_LABELS[o.difficulty] ?? o.difficulty}
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p class="sub">No build ideas yet.</p>
          )}
          <p class="sub">
            <a href="/opportunities">All opportunities →</a>
          </p>
        </div>
        <div class="panel">
          <h3>Recurring topics (14 days)</h3>
          {signals.length ? (
            <ul>
              {signals.slice(0, 6).map((s) => (
                <li>
                  <a href={`/topics/${encodeURIComponent(s.tag)}`}>{s.tag}</a>
                  <div class="sub">
                    {s.discoveries} discoveries · {s.organizations} organisations
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p class="sub">Not enough data yet.</p>
          )}
          <p class="sub">
            <a href="/trends">Signals vs. trends →</a>
          </p>
        </div>
      </aside>
    </div>
  </Layout>
);

const Stat: FC<{ n: number; l: string }> = ({ n, l }) => (
  <div class="stat">
    <div class="n">{n}</div>
    <div class="l">{l}</div>
  </div>
);

// ── Generic discovery list pages ────────────────────────────────────────────

export const ListPage: FC<{
  ctx: PageContext;
  path: string;
  title: string;
  lede: Child;
  items: DiscoverySummary[];
  moreHref: string | null;
  filter?: { base: string; active?: string };
  emptyTitle: string;
  emptyBody: Child;
}> = ({ ctx, path, title, lede, items, moreHref, filter, emptyTitle, emptyBody }) => (
  <Layout title={title} path={path} ctx={ctx}>
    <PageHead title={title} lede={lede} />
    {filter ? <CategoryFilter base={filter.base} active={filter.active} /> : null}
    {items.length ? <DiscoveryList items={items} ctx={ctx} moreHref={moreHref} /> : <Empty title={emptyTitle}>{emptyBody}</Empty>}
  </Layout>
);

// ── Opportunities ───────────────────────────────────────────────────────────

export const OpportunitiesPage: FC<{ ctx: PageContext; items: OpportunityRow[]; difficulty?: string; type?: string; moreHref: string | null }> = ({ ctx, items, difficulty, type, moreHref }) => {
  const href = (d?: string, t?: string) => {
    const q = new URLSearchParams();
    if (d) q.set("difficulty", d);
    if (t) q.set("type", t);
    const s = q.toString();
    return `/opportunities${s ? `?${s}` : ""}`;
  };
  return (
    <Layout title="Build Opportunities" path="/opportunities" ctx={ctx}>
      <PageHead
        title="Build Opportunities"
        lede="Concrete product ideas made possible, or cheaper, by recent developments. Each idea links to the discovery and sources behind it."
      />
      <nav class="filters" aria-label="Filter by difficulty">
        <a class="chip" href={href(undefined, type)} aria-current={!difficulty ? "true" : undefined}>
          Any difficulty
        </a>
        {Object.entries(DIFFICULTY_LABELS).map(([k, l]) => (
          <a class="chip" href={href(k, type)} aria-current={difficulty === k ? "true" : undefined}>
            {l}
          </a>
        ))}
      </nav>
      <nav class="filters" aria-label="Filter by opportunity type">
        <a class="chip" href={href(difficulty, undefined)} aria-current={!type ? "true" : undefined}>
          Any type
        </a>
        {Object.entries(OPPORTUNITY_LABELS).map(([k, l]) => (
          <a class="chip" href={href(difficulty, k)} aria-current={type === k ? "true" : undefined}>
            {l}
          </a>
        ))}
      </nav>
      {items.length ? (
        <>
          <div class="opps">
            {items.map((o) => (
              <OpportunityCard o={o} />
            ))}
          </div>
          {moreHref ? (
            <a class="more" href={moreHref}>
              Show more
            </a>
          ) : null}
        </>
      ) : (
        <Empty title="No build ideas yet">Ideas are generated only when a development genuinely enables something new; none match these filters.</Empty>
      )}
    </Layout>
  );
};

// ── Trends (signals until Phase 6) ──────────────────────────────────────────

export const TrendsPage: FC<{ ctx: PageContext; signals: TopicSignal[] }> = ({ ctx, signals }) => (
  <Layout title="Emerging Trends" path="/trends" ctx={ctx}>
    <PageHead title="Emerging Trends" lede="Patterns that appear across several independent discoveries." />
    <p class="notice">
      Trend detection is not built yet. Below are <b>raw recurring topics</b> from the last 21 days — signals, not confirmed trends. A trend will require at least three discoveries from at least
      two independent organisations, with evidence shown for each.
    </p>
    {signals.length ? (
      <div class="table-wrap">
        <table class="signal-table">
          <thead>
            <tr>
              <th scope="col">Topic</th>
              <th scope="col">Discoveries</th>
              <th scope="col">Organisations</th>
              <th scope="col">Sources</th>
              <th scope="col">Latest</th>
            </tr>
          </thead>
          <tbody>
            {signals.map((s) => (
              <tr>
                <td>
                  <a href={`/topics/${encodeURIComponent(s.tag)}`}>{s.tag}</a>
                </td>
                <td class="n">{s.discoveries}</td>
                <td class="n">{s.organizations}</td>
                <td class="n">{s.sources}</td>
                <td>{formatDate(s.latest, ctx)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    ) : (
      <Empty title="Not enough data yet">Topics appear here once at least two discoveries share them.</Empty>
    )}
  </Layout>
);

// ── Discovery detail ────────────────────────────────────────────────────────

const ClaimView: FC<{ claim?: Claim; fallback: string }> = ({ claim, fallback }) => (
  <div class="claim">
    <p>{claim?.text ?? fallback}</p>
    {claim?.verified && claim.quote ? (
      <span class="quote">
        <span class="badge ok">From the source</span> “{claim.quote}”
      </span>
    ) : (
      <span class="badge inf" title="The source does not state this directly; it is the analyst model's inference.">
        Analysis — not stated in the source
      </span>
    )}
  </div>
);

const Section: FC<{ n: number; title: string; children: Child }> = ({ n, title, children }) => (
  <section class="section" aria-labelledby={`s${n}`}>
    <h2 id={`s${n}`}>
      <span class="num">{n}</span>
      {title}
    </h2>
    {children}
  </section>
);

export const DetailPage: FC<{ ctx: PageContext; d: DiscoveryDetail }> = ({ ctx, d }) => {
  const claim = (field: string) => d.claims.find((c) => c.field === field);
  const facts = d.claims.filter((c) => c.field === "key_fact" && c.verified);
  const limitations = d.claims.filter((c) => c.field === "limitation");
  const primary = d.sources.find((s) => s.role === "primary");
  const total = d.verifiedClaims + d.unverifiedClaims;
  return (
    <Layout title={d.title} path={`/d/${d.slug}`} ctx={ctx}>
      <div class="crumbs">
        <a href="/">Daily Radar</a> / {CATEGORY_LABELS[d.category] ?? d.category}
      </div>
      <div class="grid">
        <div>
          <header class="detail-head">
            <div class="meta">
              {d.organization ? <span>{d.organization}</span> : null}
              {primary ? <span>{primary.source}</span> : null}
              <span>Published {formatDate(d.publishedAt, ctx)}</span>
              <Badges breakthrough={d.breakthrough} cloudflare={d.cloudflare} confidence={d.confidence} />
            </div>
            <h1>{d.title}</h1>
          </header>

          <Section n={1} title="What happened?">
            <ClaimView claim={claim("what_happened")} fallback={d.sections.whatHappened} />
          </Section>

          <Section n={2} title="Explain it simply">
            <p>{d.sections.simpleExplanation}</p>
          </Section>

          <Section n={3} title="What problem existed before?">
            <div class="label">The problem</div>
            <ClaimView claim={claim("problem")} fallback={d.sections.problem} />
            <div class="label">What was hard before</div>
            <ClaimView claim={claim("previous_limitation")} fallback={d.sections.previousLimitation} />
          </Section>

          <Section n={4} title="How does it work?">
            <ClaimView claim={claim("how_it_works")} fallback={d.sections.howItWorks} />
          </Section>

          <Section n={5} title="What changed?">
            <ClaimView claim={claim("new_capability")} fallback={d.sections.newCapability} />
            {facts.length ? (
              <>
                <div class="label">Key facts from the source</div>
                <ul>
                  {facts.map((f) => (
                    <li>
                      {f.text}
                      <span class="quote">“{f.quote}”</span>
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
          </Section>

          <Section n={6} title="Why does it matter?">
            <p>{d.sections.whyItMatters}</p>
            <p class="analysis-note">This is analysis, not a statement from the source.</p>
          </Section>

          <Section n={7} title="What can developers build with it?">
            {d.sections.applications.length ? (
              <ul>
                {d.sections.applications.map((a) => (
                  <li>{a}</li>
                ))}
              </ul>
            ) : null}
            {d.opportunities.length ? (
              <>
                <div class="label">Build ideas</div>
                <div class="opps">
                  {d.opportunities.map((o) => (
                    <OpportunityCard o={o} />
                  ))}
                </div>
              </>
            ) : (
              <p class="analysis-note">No specific build idea was strong enough to suggest.</p>
            )}
            {d.sections.learnNext.length ? (
              <>
                <div class="label">What to learn</div>
                <ul>
                  {d.sections.learnNext.map((l) => (
                    <li>{l}</li>
                  ))}
                </ul>
              </>
            ) : null}
          </Section>

          <Section n={8} title="What are its limitations?">
            {limitations.length ? limitations.map((l) => <ClaimView claim={l} fallback={l.text} />) : <p class="analysis-note">No limitations were identified from the source.</p>}
          </Section>

          <Section n={9} title="Original sources and references">
            <ul class="sources">
              {d.sources.map((s) => (
                <li>
                  <ExtLink href={String(s.url)}>{String(s.title)}</ExtLink> — {String(s.source)}
                  {s.role !== "primary" ? <span class="method">{String(s.role)}</span> : null}
                  {s.discussionUrl ? (
                    <>
                      {" "}
                      · <ExtLink href={String(s.discussionUrl)}>discussion</ExtLink>
                    </>
                  ) : null}
                  <div class="analysis-note">Published {formatDate(s.publishedAt as string | null, ctx)}</div>
                </li>
              ))}
            </ul>
            <p class="analysis-note">
              Analysed {formatDate(d.analyzedAt, ctx, true)} by {d.model} ({d.promptVersion}). {d.verifiedClaims} of {total} statements are backed by a verified quote from the source.
            </p>
          </Section>
        </div>

        <aside>
          <div class="panel">
            <div class="total">
              <ScoreTile score={Number(d.score)} />
              <div>
                <div>
                  <b>Composite score</b>
                </div>
                <div class="sub">Weighted: novelty, significance and usefulness count most; popularity least. Open a row for the reasoning.</div>
              </div>
            </div>
            <ScoreBars d={d} />
          </div>
          <div class="panel">
            <h3>Confidence</h3>
            <p>
              <span class={`badge ${d.confidence === "low" ? "low" : "ok"}`}>{d.confidence}</span> {d.confidenceReason}
            </p>
            <p class="sub">
              {d.verifiedClaims} verified · {d.unverifiedClaims} inferred
            </p>
          </div>
          <div class="panel">
            <h3>Saved</h3>
            <SaveButton slug={d.slug} saved={d.saved} />
            <form class="note-form" data-slug={d.slug}>
              <label for="note" class="sub">
                Personal note
              </label>
              <textarea id="note" name="note" maxlength={2000}>
                {d.savedNote ?? ""}
              </textarea>
              <button type="submit" class="save">
                Save note
              </button>
              <div class="status" role="status"></div>
            </form>
          </div>
          {d.tags.length ? (
            <div class="panel">
              <h3>Topics</h3>
              <div class="tags">
                {d.tags.map((t) => (
                  <a class="tag" href={`/topics/${encodeURIComponent(t)}`}>
                    {t}
                  </a>
                ))}
              </div>
            </div>
          ) : null}
        </aside>
      </div>
    </Layout>
  );
};

export const NotFoundPage: FC<{ ctx: PageContext; path: string }> = ({ ctx, path }) => (
  <Layout title="Not found" path={path} ctx={ctx}>
    <Empty title="Page not found">
      <a href="/">Back to the Daily Radar</a>
    </Empty>
  </Layout>
);
