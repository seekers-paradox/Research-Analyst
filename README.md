# Daily Frontier Radar

A technology-intelligence system on Cloudflare Workers. It collects developments from AI labs, GitHub, Hacker News, arXiv and infrastructure changelogs, then (in later phases) explains them, scores them, detects trends and suggests what to build.

Design and roadmap: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Status

| Phase | Status |
|---|---|
| 0. Scaffold (Wrangler, TypeScript, tests, CI) | ✅ done |
| 1. Source collection + database | ✅ done — see "What works" below |
| 2. AI analysis + scoring (Workers AI) | next |
| 3. Dashboard · 4. Daily briefing · 5. Notifications · 6. Trends | planned |

### What works (Phase 1)

- **Connectors:** generic RSS 2.0 / RSS 1.0 (RDF) / Atom, arXiv API, Hacker News (Algolia API), GitHub repository search ("trending" substitute), GitHub Releases watchlist.
- **Configurable sources:** 20 default sources in `src/sources/catalog.ts` are seeded into D1 once; after that D1 is the source of truth and sources are added, edited, disabled or resumed through the admin API.
- **Collection pipeline:** a cron trigger runs every 30 min and queues each source whose poll interval has elapsed (one queue message per source). A queue consumer fetches, normalises and stores items.
- **Reliability:** conditional GET (ETag / Last-Modified), timeouts, response-size cap, identifying User-Agent, queue retries with exponential backoff (honours `Retry-After` and GitHub rate-limit resets), permanent errors (404, bad config) are not retried, dead-letter queue, auto-pause of a source after 8 consecutive failures, job-run log with 30-day retention.
- **Duplicate detection:** canonical URL hash (tracking params, `www`, fragments, arXiv versions stripped), content hash, and near-identical titles from a different source within 7 days (titles whose numbers differ, e.g. `v1.2.3` vs `v1.2.4`, never match). Duplicates are kept and linked to the original (so HN points/threads can be attached to the article later) instead of being discarded.
- **Date validation:** publication dates come only from source metadata; unparseable, future or implausible dates are stored as `missing`, never guessed.
- **API:** `/health`, read API, token-protected admin API (zod-validated).

### Verified vs not verified

- ✅ 45 automated tests (unit, connector-with-fixtures, D1 integration, queue consumer, API) pass; `tsc` is clean.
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

Then put the Worker's hostname behind a Cloudflare Access application (Zero Trust → Access → Applications) so only you can reach it.

**Plan/cost notes:** verify current Cloudflare limits for Queues and D1 on your plan before deploying. At the default 20 sources the collector uses roughly 200–400 queue operations and a few thousand D1 row writes per day.

## Secrets

Secrets are only ever stored with `wrangler secret put` (encrypted) or in a local, git-ignored `.dev.vars`. They are never in `wrangler.jsonc`, the frontend, or Git.

## Project layout

```
src/
  index.ts              Worker entry: fetch (API), scheduled (cron), queue (consumer)
  env.ts                Bindings and secrets
  api/routes.ts         Hono routes, zod validation, admin auth
  pipeline/collect.ts   Enqueue due sources, collect one source, queue consumer, retry policy
  pipeline/ingest.ts    Normalise, validate dates, dedupe, store
  sources/              Connector interface, registry, catalog, feed parser, connectors/
  db/                   D1 helpers (sources, job runs)
  lib/                  url, dates, text, hash, http, log, errors
migrations/             D1 schema migrations
test/                   Vitest tests + fixtures
```
