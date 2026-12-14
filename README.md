# Daily Frontier Radar

A technology-intelligence system on Cloudflare Workers. It collects developments from AI labs, GitHub, Hacker News, arXiv and infrastructure changelogs, then (in later phases) explains them, scores them, detects trends and suggests what to build.

Design and roadmap: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Status

| Phase | Status |
|---|---|
| 0. Scaffold (Wrangler, TypeScript, tests, CI) | ✅ done |
| 1. Source collection + database | ✅ done — see "What works" below |
| 2. AI analysis + scoring (Workers AI) | ✅ built and tested with a simulated model; **not yet run against real Workers AI** |
| 3. Dashboard + discovery pages | ✅ done |
| 4. Daily briefing | ✅ built and tested with a simulated model; cron → Workflow verified locally |
| 5. Notifications · 6. Trends | planned |

### What works (Phase 1)

- **Connectors:** generic RSS 2.0 / RSS 1.0 (RDF) / Atom, arXiv API, Hacker News (Algolia API), GitHub repository search ("trending" substitute), GitHub Releases watchlist.
- **Configurable sources:** 20 default sources in `src/sources/catalog.ts` are seeded into D1 once; after that D1 is the source of truth and sources are added, edited, disabled or resumed through the admin API.
- **Collection pipeline:** a cron trigger runs every 30 min and queues each source whose poll interval has elapsed (one queue message per source). A queue consumer fetches, normalises and stores items.
- **Reliability:** conditional GET (ETag / Last-Modified), timeouts, response-size cap, identifying User-Agent, queue retries with exponential backoff (honours `Retry-After` and GitHub rate-limit resets), permanent errors (404, bad config) are not retried, dead-letter queue, auto-pause of a source after 8 consecutive failures, job-run log with 30-day retention.
- **Duplicate detection:** canonical URL hash (tracking params, `www`, fragments, arXiv versions stripped), content hash, and near-identical titles from a different source within 7 days (titles whose numbers differ, e.g. `v1.2.3` vs `v1.2.4`, never match). Duplicates are kept and linked to the original (so HN points/threads can be attached to the article later) instead of being discarded.
- **Date validation:** publication dates come only from source metadata; unparseable, future or implausible dates are stored as `missing`, never guessed.
- **API:** `/health`, read API, token-protected admin API (zod-validated).

### What works (Phase 2)

Pipeline per item: `new → prefilter → triage (batched) → deep analysis → evidence check → scoring → discovery`.

- **Prefilter (free, deterministic):** drops items older than 14 days, spam patterns, repositories without a description, and patch releases (unless they mention security/CVEs).
- **Triage** (`TRIAGE_MODEL`, default `@cf/zai-org/glm-4.7-flash`, reasoning off): 10 items per call; keeps items that are relevant, substantive and priority ≥ `TRIAGE_MIN_PRIORITY`.
- **Deep analysis** (`ANALYSIS_MODEL`, default `@cf/moonshotai/kimi-k2.6`): structured JSON (schema sent as `response_format`, validated with zod, one repair attempt). Short feed entries trigger a robots.txt-respecting fetch of the article.
- **Evidence check:** every factual field must cite verbatim quotes; quotes are verified against the stored source text (case/punctuation-insensitive, ≥3 words). Unquoted statements are stored as *unverified inference*; "key facts" without a verifiable quote are dropped. Publication dates are copied from the source item, never from the model.
- **Scoring:** five model-scored dimensions with rationales + **adoption computed from data** (stars, HN points, number of independent sources; log-scaled, weight 0.10). Novelty is reduced when recent discoveries share its topics. "Breakthrough" needs novelty ≥ 8 **and** significance ≥ 8, confidence ≥ medium and a verified "what happened".
- **Opportunities:** 0–3 build ideas per discovery (problem, target user, solution, technologies, MVP scope, difficulty, limitations).
- **Cost control:** `ANALYSIS_ENABLED=false` by default (the cron spends nothing until you turn it on), daily call caps (`TRIAGE_DAILY_LIMIT`, `ANALYSIS_DAILY_LIMIT`), queue concurrency 2, and every call logged with token counts (`GET /api/ai/usage`).
- **Reliability:** model/capacity errors are retried via the queue; invalid output is retried up to 3 times then marked `failed`; items stuck in a queue state for 3 h are recovered automatically.

### What works (Phase 3)

Server-rendered dashboard (Hono JSX, no frontend build), responsive, light/dark, works without JavaScript except saving bookmarks.

| Page | Content |
|---|---|
| `/` Daily Radar | Top discoveries of the last 24 h by composite score, max 2 per organisation; falls back to 3 days with a notice, and says so plainly when nothing qualified. Stats, recent breakthroughs, build ideas, recurring topics. |
| `/breakthroughs` | Only items that pass the breakthrough rule; category filter |
| `/trends` | Raw recurring topics (21 days) clearly labelled **signals, not confirmed trends** until Phase 6 |
| `/opportunities` | Build ideas, filter by difficulty and type, each linked to its discovery |
| `/open-source`, `/research`, `/cloudflare` | GitHub, arXiv and Cloudflare-related discoveries |
| `/saved` | Bookmarks (with optional personal note) |
| `/topics/:tag` | Discoveries sharing a topic |
| `/d/:slug` | Detail page in 9 sections: what happened, simple explanation, problem before, how it works, what changed (+ verified key facts), why it matters (labelled as analysis), what to build (+ ideas, what to learn), limitations, sources. Each statement shows its verified source quote or an "Analysis — not stated in the source" label; every score shows its rationale and whether it came from the AI or from data. |

Security: strict Content-Security-Policy (no inline scripts or styles), external links only for http(s) URLs with `rel="noopener noreferrer nofollow"`, all content escaped, bookmark writes accept same-origin JSON only. Dates display in `DISPLAY_TIMEZONE` (default `Asia/Kolkata`).

### What works (Phase 4)

Every evening at **20:30 IST** (cron `0 15 * * *`, UTC; India has no DST) the Worker starts one `BriefingWorkflow` instance per date (`briefing-YYYY-MM-DD`, so it can't run twice).

- **Selection is deterministic code, not the model.** Candidates are discoveries with a source-confirmed publication date in the last 24 h, composite score ≥ `BRIEFING_MIN_SCORE` (6), confidence not low, and not in an earlier briefing. Highest score first, up to 7, at most 2 per organisation and 3 per category, and near-repeats of a story already chosen are skipped (≥3 shared topics, or ≥2 from the same organisation). Only if fewer than 5 qualify are unbriefed items from 24–48 h added; they are marked "From the previous day".
- **Quiet days:** if nothing qualifies, the briefing is stored as *quiet* with a plain note, and no model call is made. Nothing is padded.
- **Writing:** one call to `ANALYSIS_MODEL` writes, per item, why it matters, what's newly possible, what to learn and what to build, plus **The Build of the Day** and **The Big Picture**. The model sees only the stored analyses of the selected items. Code then enforces the rules: unknown ids are dropped; items the model skipped are filled from stored analysis; the Build of the Day must cite at least one of today's items; and the Big Picture needs ≥3 items and must cite ≥2 of them. It is labelled as analysis with links to the items it draws on.
- **Fallbacks:** if the model returns unusable output, or Workers AI is still unreachable after the Workflow's retries (3, exponential from 2 min), the briefing is still published from stored analyses. It is labelled as such and has no Big Picture. If saving fails, the failure is recorded and visible on the page.
- **Durable steps:** `select` → `generate` → `persist`, each retried separately, so a failure while saving never repeats the model call. Phase 5 adds `notify`.
- **Output:** `/briefings` archive, `/briefings/:date` page, a banner on the Daily Radar, Markdown stored with each briefing (used for notifications in Phase 5), and JSON API.

### Verified vs not verified

- ✅ 107 automated tests pass (Phase 4: 22 — selection caps, repeats, backfill only below 5, quiet day, candidate filters, hallucinated ids, Big Picture/Build of the Day reference rules, fallbacks, idempotency and regeneration, Workflow steps incl. retry and failure recording, cron instance ids, API and pages; Phase 1: 45; Phase 3: 10 — page rendering, escaping, CSP, filters, 404s, bookmarks incl. cross-origin rejection; Phase 2: 30 — model-output parsing and repair, evidence verification incl. fabricated quotes, scoring rules, prefilter, robots.txt, full triage → analysis → discovery pipeline, budgets, retries, stuck-item recovery, API); `tsc` is clean. Phase 2 tests use a **simulated** Workers AI binding.
- ✅ Local run (`wrangler dev --local`) on the real GitHub items collected in Phase 1: the prefilter removed 6 patch releases, a triage batch of 10 was queued, and — with no AI available locally — the failed call was logged and the message retried rather than lost.
- ✅ Dashboard checked in a real browser (Chromium) against synthetic demo data at desktop and phone widths, light and dark: no console or CSP errors, and the Save button round-trips to D1.
- ✅ Phase 4 local run (`wrangler dev --local --test-scheduled`, demo data): firing the `0 15 * * *` cron started the real local Workflow instance `briefing-2026-12-14`. `select` picked 4 items from the last 24 h and backfilled 1 older item, leaving out a low-confidence item and one below the score threshold. Workers AI isn't available locally, so `generate` failed 4 times on the real retry schedule (2, 4, 8 min), then `generate-fallback` and `persist` published a briefing from stored analyses, labelled as such. Pages checked in Chromium (desktop and phone) with no console or CSP errors; the Radar banner links to it.
- ⚠️ **Not yet run against real Workers AI.** This includes briefing writing quality. Output quality, JSON-schema support of the chosen models, token usage and cost are unmeasured until the sample run below.
- ✅ Local end-to-end run with `wrangler dev`: cron → queue → consumer → D1. The four GitHub sources fetched **live** data (121 items, 18 cross-search duplicates detected); a second run inserted 0 new items and only refreshed star counts.
- ⚠️ **RSS/arXiv/HN feed URLs are not yet verified live.** The development sandbox cannot reach those hosts, so connectors are tested against recorded-format fixtures. The first run on your machine or on Cloudflare will confirm each URL; any wrong URL shows on `/health` and is auto-paused, and can be fixed with `PATCH /api/admin/sources/:slug`.
- ⚠️ Not deployed. Nothing has been provisioned on Cloudflare.

## Run locally

Requires Node 22+.

```sh
npm install                      # .npmrc sets legacy-peer-deps (works around an npm resolver bug)
cp .dev.vars.example .dev.vars   # set ADMIN_TOKEN; optionally GITHUB_TOKEN
npm run db:migrate:local
npx wrangler dev --test-scheduled
```

`wrangler dev` needs a Cloudflare login when the Workers AI binding is configured (the binding always calls the real, billed service). Without a login, use `npx wrangler dev --local --test-scheduled`: everything works except model calls.

In another terminal:

```sh
curl "http://localhost:8787/__scheduled?cron=*/30+*+*+*+*"   # run the collection cron once
curl http://localhost:8787/health
curl "http://localhost:8787/api/items?limit=20"
```

## Tests

```sh
npm test          # Vitest inside the Workers runtime (@cloudflare/vitest-plugin), real D1 per test file
npm run typecheck
```

CI runs both on every push (`.github/workflows/ci.yml`).

## API

| Method & path | Auth | Purpose |
|---|---|---|
| `GET /health` | – | `ok` / `degraded` (failing or paused sources) / `stale` (cron hasn't run in 65 min), item counts, recent errors |
| `GET /api/sources` | – | Sources with status, last error, failure count |
| `GET /api/items?status=&source=&since=&limit=&offset=` | – | Collected items |
| `GET /api/runs?limit=` | – | Job-run log |
| `POST /api/admin/sources` | Bearer | Add a source `{slug, name, type, url, category, organization?, pollIntervalMin?, config?, enabled?}` |
| `PATCH /api/admin/sources/:slug` | Bearer | Edit `{name?, url?, category?, organization?, pollIntervalMin?, config?, enabled?, resume?: true}` |
| `POST /api/admin/collect` | Bearer | Queue collection now `{slugs?: string[], force?: boolean}` |
| `POST /api/admin/catalog/sync` | Bearer | Insert catalog sources that don't exist yet |
| `GET /api/discoveries?category=&tag=&breakthrough=&cloudflare=&sourceCategory=&minScore=&since=&sort=score\|recent` | – | Analysed discoveries |
| `GET /api/discoveries/:slug` | – | Full discovery: 9 sections, scores + rationales, claims with quotes and verified flags, sources, tags, opportunities |
| `GET /api/ai/usage?days=7` | – | Model calls, tokens and latency per day/stage/model |
| `GET /api/bookmarks` · `PUT /api/bookmarks/:slug` `{note?}` · `DELETE /api/bookmarks/:slug` | same-origin | Saved discoveries |
| `GET /api/briefings?limit=&offset=` | – | Briefing archive (date, status, item count, lead item, Build of the Day title) |
| `GET /api/briefings/:date` | – | Full briefing: items, Build of the Day, Big Picture with references, Markdown |
| `POST /api/admin/briefing` | Bearer | Run the briefing now, without the Workflow: `{windowEnd?: ISO time (default now), regenerate?: boolean}`. Costs one model call unless it's a quiet day. |
| `POST /api/admin/analyze` | Bearer | `{itemIds: [..]}` analyse specific items now (skips triage), or `{maxTriageBatches, maxAnalyses}` run one pass even when `ANALYSIS_ENABLED=false`. Daily caps still apply. |

Source types and their `config`:

| type | url | config |
|---|---|---|
| `rss` | feed URL | `{maxItems?: 50}` |
| `arxiv` | full arXiv API query URL | – |
| `hn` | `https://hn.algolia.com/api/v1/search_by_date` | `{minPoints?: 100, lookbackHours?: 48, tags?: "story"}` |
| `github_search` | `https://api.github.com/search/repositories` | `{query?: "topic:mcp", minStars?: 50, createdWithinDays?: 7, perPage?: 30}` |
| `github_releases` | `https://api.github.com` | `{repos: ["owner/name"], includePrereleases?: false, perRepo?: 5}` |

The read API is unauthenticated by design for a single-user tool; protect the deployed Worker with **Cloudflare Access** (see below).

## Deploy (requires your approval and Cloudflare account)

Nothing below has been run. Commands that create resources on your account:

```sh
npx wrangler login
npx wrangler d1 create radar                     # copy the database_id into wrangler.jsonc
npx wrangler queues create radar-collect
npx wrangler queues create radar-collect-dlq
npm run db:migrate:remote
npx wrangler secret put ADMIN_TOKEN              # long random string
npx wrangler secret put GITHUB_TOKEN             # optional, fine-grained, public read-only
npx wrangler deploy
```

Additional resources for Phase 2:

```sh
npx wrangler queues create radar-analyze
npx wrangler queues create radar-analyze-dlq
```

Phase 4 adds a Workflow (`radar-briefing`), created automatically by `wrangler deploy`, and a second cron. Optionally set `PUBLIC_BASE_URL` in `wrangler.jsonc` to the dashboard URL so briefing links are absolute.

**First real Workers AI run (small sample, recommended before enabling):**

```sh
# 1. two triage batches (20 items) — 2 triage calls
curl -X POST $URL/api/admin/analyze -H "authorization: Bearer $ADMIN_TOKEN" -H "content-type: application/json" -d '{"maxTriageBatches": 2}'
# 2. deep-analyse up to 20 triaged items
curl -X POST $URL/api/admin/analyze -H "authorization: Bearer $ADMIN_TOKEN" -H "content-type: application/json" -d '{"maxTriageBatches": 0, "maxAnalyses": 20}'
# 3. a briefing from what was analysed (one model call)
curl -X POST $URL/api/admin/briefing -H "authorization: Bearer $ADMIN_TOKEN" -H "content-type: application/json" -d '{}'
# 4. inspect quality and cost
curl $URL/api/discoveries?sort=recent
curl $URL/api/ai/usage?days=1
```

Only then set `"ANALYSIS_ENABLED": "true"` in `wrangler.jsonc` and redeploy.

Then put the Worker's hostname behind a Cloudflare Access application (Zero Trust → Access → Applications) so only you can reach it.

**Plan/cost notes:** verify current Cloudflare limits for Queues and D1 on your plan before deploying. At the default 20 sources the collector uses roughly 200–400 queue operations and a few thousand D1 row writes per day.

## Secrets

Secrets are only ever stored with `wrangler secret put` (encrypted) or in a local, git-ignored `.dev.vars`. They are never in `wrangler.jsonc`, the frontend, or Git.

## Project layout

```
src/
  index.ts              Worker entry: fetch (API), scheduled (crons), queue (consumers), BriefingWorkflow export
  env.ts                Bindings and secrets
  api/routes.ts         Hono routes, zod validation, admin auth
  pipeline/collect.ts   Enqueue due sources, collect one source, queue consumer, retry policy
  pipeline/ingest.ts    Normalise, validate dates, dedupe, store
  pipeline/analysis.ts  Budgeted scheduling, triage/analysis queue consumer, recovery
  briefing/             select (deterministic), generate (model + validation + fallback), store (D1, Markdown), run (Workflow + cron)
  ai/provider.ts        Workers AI calls: JSON schema, validation, repair, call log
  analysis/             prefilter, triage, analyze (prompt + schema), evidence, scoring, persist, article fetch
  sources/              Connector interface, registry, catalog, feed parser, connectors/
  db/                   D1 helpers (sources, job runs, discoveries, bookmarks)
  web/                  Dashboard: routes, pages, components, CSS/JS assets
  lib/                  url, dates, text, hash, http, log, errors
migrations/             D1 schema migrations
test/                   Vitest tests + fixtures
```
