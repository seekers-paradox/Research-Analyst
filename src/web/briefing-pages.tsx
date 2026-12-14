import type { FC } from "hono/jsx";
import type { BriefingView } from "../briefing/store";
import { formatBriefingDate } from "../briefing/store";
import { CATEGORY_LABELS, DIFFICULTY_LABELS, Empty, ExtLink, formatDate, Layout, PageHead, ScoreTile, type PageContext } from "./components";

type ArchiveRow = { date: string; status: string; itemCount: number; generatedAt: string | null; generation: string | null; lead: string | null; buildTitle: string | null };

const STATUS_TEXT: Record<string, string> = {
  ready: "",
  quiet: "Quiet day: nothing met the bar",
  generating: "Being generated",
  failed: "Generation failed",
};

export const BriefingArchivePage: FC<{ ctx: PageContext; rows: ArchiveRow[]; moreHref: string | null }> = ({ ctx, rows, moreHref }) => (
  <Layout title="Daily Briefing" path="/briefings" ctx={ctx}>
    <PageHead
      title="Daily Briefing"
      lede="Five to seven developments worth your attention, compiled every evening at 8:30 PM IST from the last 24 hours. On a quiet day the briefing says so instead of padding."
    />
    {rows.length ? (
      <div class="list">
        {rows.map((r) => (
          <article class="card briefing-row">
            <div class="score">{r.status === "ready" ? r.itemCount : "–"}</div>
            <div>
              <h2>
                <a href={`/briefings/${r.date}`}>{formatBriefingDate(r.date)}</a>
              </h2>
              <div class="meta">
                <span>{r.status === "ready" ? `${r.itemCount} ${r.itemCount === 1 ? "discovery" : "discoveries"}` : STATUS_TEXT[r.status] ?? r.status}</span>
                {r.generation === "fallback" ? <span>Written from stored analysis (model unavailable)</span> : null}
                {r.generatedAt ? <span>Generated {formatDate(r.generatedAt, ctx, true)}</span> : null}
              </div>
              {r.lead ? <p class="why">Lead: {r.lead}</p> : null}
              {r.buildTitle ? <p class="why">Build of the Day: {r.buildTitle}</p> : null}
            </div>
            <div />
          </article>
        ))}
      </div>
    ) : (
      <Empty title="No briefings yet">The first briefing is compiled at 8:30 PM IST once discoveries have been analysed.</Empty>
    )}
    {moreHref ? (
      <a class="more" href={moreHref}>
        Older briefings
      </a>
    ) : null}
  </Layout>
);

export const BriefingPage: FC<{ ctx: PageContext; b: BriefingView }> = ({ ctx, b }) => (
  <Layout title={`Briefing — ${formatBriefingDate(b.date)}`} path="/briefings" ctx={ctx}>
    <div class="crumbs">
      <a href="/briefings">Daily Briefing</a> / {b.date}
    </div>
    <PageHead
      title={formatBriefingDate(b.date)}
      lede={
        <>
          Covers {formatDate(b.windowStart, ctx, true)} to {formatDate(b.windowEnd, ctx, true)}.
          {b.generation === "fallback" ? " The writing model was unavailable, so this briefing uses the stored analysis of each discovery." : ""}
        </>
      }
    />
    {b.status === "quiet" ? (
      <Empty title="Quiet day">
        Nothing in the last 24 hours met the bar for the briefing, and nothing is padded in to fill space. See the <a href="/">Daily Radar</a> for everything that was analysed.
      </Empty>
    ) : b.status === "failed" ? (
      <Empty title="This briefing could not be generated">It will be retried; the error has been logged. {b.error ? <span class="analysis-note">({b.error})</span> : null}</Empty>
    ) : b.status === "generating" ? (
      <Empty title="Being generated">Check back in a few minutes.</Empty>
    ) : (
      <>
        <ol class="list briefing-items">
          {b.items.map((i) => (
            <li class="section briefing-item">
              <div class="briefing-head">
                <ScoreTile score={i.score} />
                <div>
                  <h2>
                    <span class="num">{i.position}.</span>
                    <a href={`/d/${i.slug}`}>{i.title}</a>
                  </h2>
                  <div class="meta">
                    {i.organization ? <span>{i.organization}</span> : null}
                    <span>{CATEGORY_LABELS[i.category] ?? i.category}</span>
                    <ExtLink href={i.url}>{i.sourceName}</ExtLink>
                    {i.older ? <span class="badge warn">From the previous day</span> : null}
                  </div>
                </div>
              </div>
              <p>{i.whatHappened}</p>
              <div class="label">Why it matters</div>
              <p>{i.whyItMatters}</p>
              <div class="label">What is newly possible</div>
              <p>{i.newlyPossible}</p>
              <div class="label">What to learn</div>
              <p>{i.whatToLearn}</p>
              <div class="label">What you could build</div>
              <p>{i.whatToBuild}</p>
            </li>
          ))}
        </ol>
        {b.buildOfDay ? (
          <section class="section" aria-labelledby="bod">
            <h2 id="bod">The Build of the Day: {b.buildOfDay.title}</h2>
            <dl class="bod">
              <dt>Problem</dt>
              <dd>{b.buildOfDay.problem}</dd>
              <dt>For</dt>
              <dd>{b.buildOfDay.targetUser}</dd>
              <dt>Solution</dt>
              <dd>{b.buildOfDay.solution}</dd>
              <dt>MVP scope</dt>
              <dd>{b.buildOfDay.mvpScope}</dd>
              <dt>Technologies</dt>
              <dd>{b.buildOfDay.technologies.join(", ") || "—"}</dd>
              <dt>Difficulty</dt>
              <dd>{DIFFICULTY_LABELS[b.buildOfDay.difficulty] ?? b.buildOfDay.difficulty}</dd>
              <dt>Why today</dt>
              <dd>{b.buildOfDay.whyToday}</dd>
              <dt>Based on</dt>
              <dd>
                {b.buildOfDay.basedOn.map((r, n) => (
                  <>
                    {n ? ", " : ""}
                    <a href={`/d/${r.slug}`}>{r.title}</a>
                  </>
                ))}
              </dd>
            </dl>
          </section>
        ) : null}
        {b.bigPicture ? (
          <section class="section" aria-labelledby="bp">
            <h2 id="bp">The Big Picture</h2>
            <p>{b.bigPicture.text}</p>
            <p class="analysis-note">
              Analysis drawn from:{" "}
              {b.bigPicture.refs.map((r, n) => (
                <>
                  {n ? ", " : ""}
                  <a href={`/d/${r.slug}`}>{r.title}</a>
                </>
              ))}
              . It is an interpretation of these items, not a claim made by any source.
            </p>
          </section>
        ) : b.items.length < 3 ? (
          <p class="notice">No Big Picture today: with fewer than three items there isn't enough to generalise from.</p>
        ) : b.generation === "fallback" ? (
          <p class="notice">No Big Picture today: it is only written by the model, which was unavailable.</p>
        ) : (
          <p class="notice">No Big Picture today: these developments don't share a pattern clear enough to generalise from.</p>
        )}
        <p class="analysis-note">
          {b.generation === "fallback"
            ? "The commentary is taken from each discovery's stored analysis."
            : `The commentary is written by a model from each discovery's stored analysis${b.model ? ` (${b.model})` : ""}.`}{" "}
          Facts are on each discovery's page with the quoted source text.
        </p>
      </>
    )}
  </Layout>
);

/** Small banner on the Daily Radar pointing at today's briefing. */
export const BriefingBanner: FC<{ b: { date: string; status: string; itemCount: number } | null }> = ({ b }) =>
  b && (b.status === "ready" || b.status === "quiet") ? (
    <p class="notice">
      {b.status === "ready" ? (
        <>
          Today's briefing is ready: <a href={`/briefings/${b.date}`}>{b.itemCount} {b.itemCount === 1 ? "discovery" : "discoveries"} worth your attention</a>.
        </>
      ) : (
        <>
          Today's briefing: <a href={`/briefings/${b.date}`}>a quiet day</a>, with nothing that met the bar.
        </>
      )}
    </p>
  ) : null;
