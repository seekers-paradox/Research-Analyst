# Daily Frontier Radar — Architecture & Implementation Plan

Status: **Phases 0–4 implemented** (see README for what is verified). Original repository was empty, so this is a greenfield design.

---

## 1. Design principles

1. **One Worker, one deploy.** Backend API, cron handlers, queue consumers, workflow and the server-rendered dashboard live in a single TypeScript Worker. Split later only if a real scaling reason appears.
2. **Facts come from sources, judgement comes from the model.** Titles, URLs, dates, authors, star counts and points are taken from source metadata by deterministic code. The LLM only interprets text it was given, and every claim it makes must cite a quote from that text.
3. **Popularity is a signal, not a score.** Adoption metrics (stars, HN points) are computed, capped, and shown separately from novelty and technical significance.
4. **Rules that protect quality are enforced in code, not prompts.** "A trend needs ≥3 discoveries from ≥2 independent organisations", "no date the source didn't give", "don't pad the briefing" — all checked by code.
5. **Every Cloudflare service must earn its place.** See §3.

## 2. System overview

```
             ┌──────────────── Cron Triggers ─────────────────┐
             │ */30 * * * *  collection tick                  │
             │ 0 15 * * *    daily briefing (= 20:30 IST)     │
             │ 0 3 * * 1     weekly trend recompute           │
             └───────┬──────────────────────┬─────────────────┘
                     │                      │
          (due sources only)        start BriefingWorkflow
                     ▼                      ▼
             ┌──────────────┐      ┌───────────────────────────┐
             │ collect-queue│      │ Workflow: select → write  │
             │ 1 msg/source │      │ → validate → persist →    │
             └──────┬───────┘      │ notify (each step retried)│
                    ▼              └───────────────────────────┘
   Connector.fetch() → normalise → validate date → canonicalise URL
                    → dedupe (url hash / content hash / title sim.)
                    → insert raw_items
                    ▼
             ┌──────────────┐
             │ analyze-queue│  (concurrency-limited = LLM rate limit)
             └──────┬───────┘
                    ▼
     Stage A: triage (cheap model) — relevant? category? merge with existing?
     Stage B: deep analysis (strong model) — structured JSON + evidence quotes
            → evidence verifier (quotes must exist in source text)
            → scoring (LLM rubric + computed signals)
            → discoveries / claims / scores / tags / opportunities
                    ▼
                   D1  ◄──── Hono API (zod-validated) ◄──── SSR dashboard (Hono JSX)
```

## 3. Cloudflare services and why each is used

| Service | Responsibility | Why it is needed |
|---|---|---|
| **Workers** | API, connectors, analysis, SSR dashboard | Core runtime. |
| **Cron Triggers** | Collection tick, daily briefing at 15:00 UTC (20:30 IST), weekly trend job | Scheduling. Cron is UTC; IST has no DST so `0 15 * * *` is stable. |
| **Queues** | `collect` (one message per due source) and `analyze` (one message per new item) + dead-letter queues | Isolates per-source failures, gives automatic retries with backoff, and caps LLM concurrency (`max_concurrency`) — this is the rate limiter for the model API. A single cron invocation can't safely fetch 30 sources and run 100 LLM calls within limits. |
| **D1** | All structured data | Relational queries (joins for trends, scoring, bookmarks); migrations via Wrangler. |
| **Workflows** | Daily briefing pipeline (Phase 4) and trend recompute (Phase 6) | Multi-step, LLM-heavy, must not double-send notifications. Durable steps mean a failure in "notify" retries only that step instead of regenerating the briefing. Not used for per-item analysis — a queue message is enough there. |
| **Workers AI** | Triage + analysis + briefing writing | **Decided: Workers AI models only.** A small model for triage, a larger instruction-tuned model with JSON mode for deep analysis. Model IDs are configuration (`vars`), chosen against the current Workers AI catalog at Phase 2, and wrapped behind an `LLMProvider` interface so they can be swapped. |
| ~~Static Assets~~ | CSS and a tiny client script (bookmark toggle) | **Changed:** served by the Worker itself from `src/web/assets.ts` with cache headers. Two small files did not justify a separate assets pipeline; revisit if the frontend grows. |
| **R2** | *Not in MVP.* | D1 stores a capped excerpt (~8 KB) of source text, which is what the analyser sees. Add R2 only if we start storing full paper PDFs. |
| **Vectorize** | *Not in MVP; optional Phase 6 upgrade.* | Trends start with LLM-normalised tags + SQL co-occurrence. Add embeddings only if tag clustering proves too coarse. |
| **Cloudflare Access** | Protect the dashboard | Single-user app; bookmark writes and the raw feed shouldn't be public. Free tier covers this. |

Libraries (kept minimal): `hono` (routing + JSX SSR, no frontend build step), `zod` (API + LLM-output validation), `fast-xml-parser` (RSS/Atom/arXiv). Dev: `wrangler`, `vitest`, `@cloudflare/vitest-pool-workers`, `typescript`.

## 4. Source connectors

All connectors implement one interface and are configured as rows in the `sources` table (seeded from `sources.config.ts`, editable without code changes for generic types):

```ts
interface Connector {
  type: SourceType;               // 'rss' | 'github_releases' | 'github_search' | 'hn' | 'arxiv' | ...
  fetch(source: SourceRow, ctx: FetchContext): Promise<NormalisedItem[]>;
}
// FetchContext: conditional-GET (ETag / Last-Modified), per-host politeness delay,
// User-Agent identifying the bot (generic, no personal data), timeout, logger.
```

| Category | Source | Connector | Notes / risk |
|---|---|---|---|
| AI labs | OpenAI news, Google DeepMind blog, Meta AI blog, Hugging Face blog | `rss` | Feed URLs must be verified at implementation time; some labs change or drop feeds. |
| AI labs | Anthropic news/research | `rss` if a feed exists, else `html_list` (robots-checked, listing page only) | Flagged: may not have an official feed. |
| Dev tools | GitHub "trending" | `github_search` (official REST search: repos created in last N days, sorted by stars) | GitHub Trending has no API; scraping it is avoided. Needs a GitHub token secret for rate limits. |
| Dev tools | GitHub Releases for a watchlist (e.g. MCP SDKs, agent frameworks, wrangler, workerd) | `github_releases` (Atom or REST) | Watchlist is configurable. |
| Dev tools | Hacker News | `hn` (official Firebase API or Algolia API, front page + Show HN, min-points threshold) | HN items that link to a URL we already have become *discussion signals*, not new discoveries. |
| Dev tools | Product Hunt | `producthunt` (official GraphQL, token) | **Deferred** — API terms restrict commercial use and need a token; low signal for this purpose. |
| Research | arXiv cs.AI, cs.LG, cs.CL, cs.SE, cs.DC | `arxiv` (official API/RSS, ≥3 s between requests) | High volume: triage is essential. |
| Infra | Cloudflare Blog, Cloudflare Changelog, AWS What's New, Google Cloud release notes | `rss` | Cloudflare items are additionally tagged for *Cloudflare Watch*. |
| Emerging | MCP, agent frameworks, coding agents | Not a separate connector — covered by GitHub watchlist + search queries (`topic:mcp`, `topic:ai-agents`) + HN + tagging | Keeps the source list small. |

**Reliability per source:** conditional GET, timeout, retry via queue (exponential backoff, max 3), `consecutive_failures` counter with auto-pause after N failures (surfaced on the health page), per-host minimum interval.

## 5. Intelligence engine

### 5.1 Pipeline per item

1. **Normalise**: canonical URL (lower-case host, strip `utm_*`/`ref`/fragments/trailing slash), `url_hash`, `content_hash` of normalised text.
2. **Date validation**: date must come from the source (`pubDate`, API field). Reject future dates (>1 h skew), flag missing dates (`published_at_confidence = 'fetched'`, excluded from "last 24 h" logic). Never inferred by the LLM.
3. **Deduplicate**:
   - exact: same `url_hash` or `content_hash` → mark duplicate;
   - cross-source: HN/discussion pointing at a known URL → attach as `discussion` signal;
   - near-duplicate: title trigram similarity ≥ threshold within 7 days, same org → corroborating source on the existing discovery.
4. **Triage (cheap model)**: `{relevant: bool, category, org, is_substantive, reason}`. Filters marketing fluff, hiring posts, minor patch releases. Items below threshold stop here (kept for audit, status `triaged_out`).
5. **Deep analysis (strong model)**: strict JSON schema (zod-validated, one repair retry). Fields: what_happened, simple_explanation (with a concrete example), problem, previous_limitation, new_capability, how_it_works, why_it_matters, applications[], limitations[], learn_next[], opportunities[], tags[], confidence, and **for every factual field an `evidence` array of verbatim quotes from the supplied text**.
6. **Evidence verifier (deterministic)**: each quote is whitespace/case-normalised and must be a substring of the stored source excerpt. Claims without a verified quote are either dropped or rendered with an explicit *"model inference — not stated in source"* label. Model-sourced "facts" with no quote (numbers, dates, benchmark results) are dropped.
7. **Scoring** (below) → persist.

Prompts are versioned (`prompt_version` stored on each discovery) so analyses can be re-run when prompts improve.

### 5.2 Transparent scoring

Each dimension is 0–10 with a stored rationale and method:

| Dimension | Method | Notes |
|---|---|---|
| Novelty | LLM rubric **+** computed penalty if similar discoveries (shared tags/title sim.) exist in last 30 days | "Third agent framework this week" gets lower novelty. |
| Technical significance | LLM rubric with anchored examples | e.g. 2 = config option, 5 = notable perf/feature, 8 = new capability class. |
| Practical usefulness | LLM rubric | Can a solo dev use it this month? |
| Adoption signals | **Computed** from stars velocity, HN points/comments, number of independent sources | Log-scaled and capped. |
| Potential impact | LLM rubric | |
| Emerging-tech relevance | LLM rubric + tag match with active trends | |

`composite = Σ wᵢ·scoreᵢ` with configurable weights; default adoption weight is the lowest (0.10) so popularity cannot dominate. `is_breakthrough` requires novelty ≥ 8 **and** significance ≥ 8 **and** confidence ≥ medium — not a high composite alone. The detail page shows every score, its rationale and how it was computed.

### 5.3 Opportunity detection

For discoveries above a composite threshold the analyser answers the five opportunity questions (replace an expensive service / automate a manual workflow / cut infra cost / enable a previously impractical product / combine technologies) and emits 0–3 build ideas with: problem, target user, solution, technologies, MVP scope, difficulty (S/M/L), limitations. Zero ideas is a valid answer. Phase 6 adds *combination* ideas generated from a trend's discoveries.

### 5.4 Trend detection (Phase 6)

- Tags are normalised to a controlled vocabulary (LLM proposes, code merges via alias table).
- A **trend candidate** requires, within a rolling 21-day window: ≥ 3 discoveries, ≥ 2 distinct organisations, ≥ 2 distinct source types. Enforced in SQL.
- Status: `candidate → emerging` (count/velocity rising week-over-week) → `established` → `fading`.
- An LLM names and explains the trend **only from the linked discoveries' stored analyses**, and every statement links to evidence discoveries.
- Signals tracked: repeated themes, related projects, cross-company capability appearance, rising adoption, "cheaper/easier" claims (from verified evidence).

## 6. Database schema (D1 / SQLite)

```sql
sources(id PK, slug UNIQUE, name, type, url, category, config_json, enabled,
        poll_interval_min, last_polled_at, last_success_at, last_status,
        etag, last_modified, consecutive_failures, created_at)

raw_items(id PK, source_id FK, external_id, url, canonical_url, url_hash,
          title, author, published_at, published_at_confidence,   -- 'source' | 'fetched'
          fetched_at, content_excerpt, content_hash, metrics_json,  -- stars, points, comments
          status,          -- new | triaged_out | queued | analyzed | duplicate | failed
          duplicate_of FK, triage_json, error,
          UNIQUE(source_id, external_id))
  INDEX(url_hash), INDEX(content_hash), INDEX(status), INDEX(published_at)

discoveries(id PK, slug UNIQUE, title, category, organization, published_at,
            what_happened, simple_explanation, problem, previous_limitation,
            new_capability, how_it_works, why_it_matters,
            applications_json, limitations_json, learn_next_json,
            confidence,       -- low | medium | high
            composite_score, is_breakthrough, is_cloudflare,
            model, prompt_version, analyzed_at, updated_at)
  INDEX(published_at), INDEX(composite_score), INDEX(category)

discovery_sources(discovery_id FK, item_id FK, role)  -- primary | corroborating | discussion
claims(id PK, discovery_id FK, field, text, evidence_quote, item_id FK,
       verified BOOLEAN)                               -- traceability
scores(discovery_id FK, dimension, value, rationale, method, PRIMARY KEY(discovery_id, dimension))
tags(id PK, kind, name UNIQUE); tag_aliases(alias PK, tag_id FK)
discovery_tags(discovery_id, tag_id, PRIMARY KEY(...))
opportunities(id PK, discovery_id FK NULL, trend_id FK NULL, title, problem,
              target_user, solution, technologies_json, mvp_scope, difficulty,
              limitations, kind, created_at)
trends(id PK, slug UNIQUE, name, description, status, first_seen, last_seen,
       discovery_count, org_count, momentum, rationale, updated_at)
trend_discoveries(trend_id, discovery_id, PRIMARY KEY(...))
briefings(id PK, date UNIQUE, status, big_picture, build_of_day_json,
          markdown, generated_at, model, prompt_version)
briefing_items(briefing_id, discovery_id, position, why_today,
               PRIMARY KEY(briefing_id, discovery_id))
bookmarks(discovery_id PK FK, note, created_at)
deliveries(id PK, briefing_id FK, channel, status, attempts, last_error,
           delivered_at, UNIQUE(briefing_id, channel))  -- idempotent sends
job_runs(id PK, kind, started_at, finished_at, status, stats_json, error)  -- health/monitoring
```

Migrations live in `migrations/NNNN_*.sql` and are applied with `wrangler d1 migrations apply`.

## 7. Dashboard & API

Server-rendered with Hono JSX (no SPA build), responsive CSS, minimal JS for bookmarking and filters.

| Route | Content |
|---|---|
| `/` Daily Radar | Today's top discoveries (last 24 h, by composite, diversity-capped) |
| `/breakthroughs` | `is_breakthrough = 1` |
| `/trends`, `/trends/:slug` | Trends with evidence discoveries, status, momentum |
| `/opportunities` | Build ideas, filter by difficulty / tech |
| `/open-source` | GitHub search + releases + Show HN |
| `/research` | arXiv, explained simply |
| `/cloudflare` | `is_cloudflare = 1` |
| `/saved` | Bookmarks with notes |
| `/d/:slug` | Detail page in the 9-section structure (what happened → simple explanation → problem before → how it works → what changed → why it matters → what to build → limitations → sources), with scores + rationales and verified/unverified claim markers |
| `/briefings`, `/briefings/:date` | Archive |
| `/health` | Sources status, last runs, queue backlog, failures |

JSON API under `/api/*` (zod-validated query/body): `GET /api/discoveries`, `GET /api/discoveries/:slug`, `POST/DELETE /api/bookmarks/:id`, `GET /api/trends`, `GET /api/briefings/:date`, `GET /api/health`, `POST /api/admin/run/:job` (admin token, for manual triggers).

## 8. Daily briefing & notifications

**Selection (deterministic):** discoveries with source-confirmed `published_at` in the last 24 h, composite ≥ threshold, not previously briefed, max 2 per organisation and 3 per category (the plan said 2; 3 was chosen so a day dominated by one category, e.g. AI agents, can still fill a 5–7 item briefing), near-repeats skipped, up to 7. Only if fewer than 5 qualify, unbriefed items from 24–48 h may be added (marked). Otherwise the briefing contains fewer — possibly a "quiet day" note with zero items. Nothing is padded.

**Writing (LLM):** given only the selected discoveries' stored analyses, produce per item: what happened / why it matters / newly possible / what to learn / what to build; then **The Build of the Day** (one idea, chosen from stored opportunities or a combination of today's items) and **The Big Picture**. Output validated; every item links to its detail page and original sources.

**Workflow steps (implemented):** `select` → `generate` (model output validated in code; falls back to stored analyses when the model is unusable or unreachable) → `persist`; Phase 5 adds `notify(channel)` per channel. Delivery is idempotent via `deliveries UNIQUE(briefing_id, channel)`.

**Notifications:** `Notifier` interface (`send(briefing): Promise<Result>`), one implementation per channel, selected by config. Credentials only as `wrangler secret`s (encrypted), never in `wrangler.toml`, the frontend, or Git. `.dev.vars` is git-ignored.

## 9. Decisions needed before / during implementation

1. ~~LLM provider~~ — **decided: Cloudflare Workers AI.** Two tiers (small triage model, larger analysis model), both Workers AI. Because open models are weaker at strict JSON and grounded reasoning than frontier APIs, Phase 2 leans harder on code-side safeguards: JSON-mode / schema-guided output, zod validation with one repair retry, the quote verifier, and a pre-filter (heuristics such as minimum stars/points, known-noise patterns) to keep the model's input small. Workers AI usage is billed in Neurons beyond the free daily allocation; I'll measure real token volume on a small sample before enabling it on the full stream.
2. **Notification channel** for Phase 5: Telegram bot, Discord webhook, or email.
3. **Cloudflare account/plan.** I will check current plan limits for Queues, Workflows and D1 before relying on them; some limits may require Workers Paid. Nothing is deployed or provisioned without your approval.
4. **Dashboard protection:** Cloudflare Access (recommended) vs. a shared-secret login.
5. **GitHub token** (fine-grained, public read-only) for the GitHub connectors' rate limits.

## 10. Roadmap

Each phase ends with: tests passing, a written summary of what works and what doesn't, and run/deploy docs updated.

| Phase | Scope | Done when |
|---|---|---|
| **0. Scaffold** | Wrangler project, TS strict, Hono, Vitest with workers pool, lint, CI (GitHub Actions: typecheck + test), `.dev.vars.example`, migrations framework | `npm test` green; `wrangler dev` serves `/health` with local D1 |
| **1. Collection + DB** | Schema migration, connector interface, `rss`, `arxiv`, `hn`, `github_search`, `github_releases`; URL canonicalisation, date validation, dedupe, collect queue, job logging, health page | Fixture-based tests for each connector & dedupe; local run against live feeds shows items stored with no duplicates on re-run |
| **2. Analysis + scoring** | LLM provider abstraction, triage, deep analysis, evidence verifier, scoring, analyze queue with concurrency limits | Tests with a mocked LLM incl. hallucinated-quote rejection; small paid trial run **only after your OK** |
| **3. Dashboard** | All sections, detail page, bookmarks, filters, responsive layout | Route tests; screenshots reviewed |
| **4. Daily briefing** | Selection logic, BriefingWorkflow, archive pages, 20:30 IST cron | Tests for selection (incl. quiet day, diversity caps); generated sample briefing |
| **5. Notifications** | Notifier interface + chosen channel, idempotent deliveries, retries | Test with mocked transport; one real test send with your credentials |
| **6. Trends + opportunities** | Tag normalisation, trend rules, weekly workflow, trend pages, combination ideas | Tests proving single-article "trends" are rejected |

## 11. Risks and limitations

- **Source access:** some labs lack official feeds; feeds change URLs. Mitigation: per-source health, auto-pause, `html_list` fallback only where robots.txt allows.
- **Hallucination:** reduced, not eliminated, by quote verification. Interpretive fields ("why it matters") are opinion by nature and are labelled as analysis, not fact.
- **Excerpt-only analysis:** many feeds give a summary, not the full article. The analyser fetches the linked page (robots-checked, size-capped) when the feed text is too short; otherwise confidence is lowered.
- **"Breakthrough" judgement is subjective.** Transparent rubric + stored rationales let you see and tune it; weights are configurable.
- **Cost:** LLM tokens are the main variable cost; triage gating and concurrency caps keep it bounded. Cloudflare free-tier limits may be exceeded by queue operations at higher source counts.
- **D1 limits:** fine for this volume (single user, thousands of rows/day at most).
- **Trend detection needs history:** it won't produce meaningful results until a few weeks of data exist. Backfilling from feeds is possible but limited to what feeds still expose.
- **Noisy GitHub search results:** the first live run showed that recently-created, high-star repositories include spam/low-quality entries. Phase 2 triage (plus heuristics like star velocity vs. account age) must filter these.
- **Development sandbox:** the build environment here can't reach most source sites, so connector tests use recorded fixtures; live verification happens with `wrangler dev` on your machine or after deployment.
