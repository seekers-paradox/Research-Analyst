import type { SourceCategory, SourceType } from "./types";

export interface CatalogSource {
  slug: string;
  name: string;
  type: SourceType;
  url: string;
  category: SourceCategory;
  organization: string | null;
  pollIntervalMin: number;
  config?: Record<string, unknown>;
  enabled?: boolean;
}

/**
 * Default sources. These are *seeds*: they are inserted into the `sources` table
 * once (existing rows are never overwritten), after which the database is the
 * source of truth and sources are managed through /api/admin/sources.
 *
 * Feed URLs could not be fetched from the development sandbox, so they are
 * unverified until the first live run; failing sources show on /health and are
 * auto-paused after repeated failures.
 *
 * Not included yet (no official feed found):
 *   - Anthropic news/research (https://www.anthropic.com/news: HTML listing, no RSS advertised)
 *   - Meta AI blog
 *   - Product Hunt (official API requires a token and restricts commercial use)
 */
export const SOURCE_CATALOG: CatalogSource[] = [
  // ── AI labs ────────────────────────────────────────────────────────────────
  { slug: "openai-news", name: "OpenAI News", type: "rss", url: "https://openai.com/news/rss.xml", category: "ai_labs", organization: "OpenAI", pollIntervalMin: 120 },
  { slug: "google-deepmind-blog", name: "Google DeepMind Blog", type: "rss", url: "https://deepmind.google/blog/rss.xml", category: "ai_labs", organization: "Google DeepMind", pollIntervalMin: 180 },
  { slug: "google-research-blog", name: "Google Research Blog", type: "rss", url: "https://research.google/blog/rss/", category: "ai_labs", organization: "Google Research", pollIntervalMin: 180 },
  { slug: "huggingface-blog", name: "Hugging Face Blog", type: "rss", url: "https://huggingface.co/blog/feed.xml", category: "ai_labs", organization: "Hugging Face", pollIntervalMin: 180 },

  // ── Developer tools ────────────────────────────────────────────────────────
  { slug: "hacker-news", name: "Hacker News (≥100 points)", type: "hn", url: "https://hn.algolia.com/api/v1/search_by_date", category: "dev_tools", organization: null, pollIntervalMin: 60, config: { minPoints: 100, lookbackHours: 48 } },
  { slug: "show-hn", name: "Show HN (≥50 points)", type: "hn", url: "https://hn.algolia.com/api/v1/search_by_date", category: "dev_tools", organization: null, pollIntervalMin: 120, config: { tags: "show_hn", minPoints: 50, lookbackHours: 72 } },
  { slug: "github-new-repos", name: "GitHub: fast-rising new repositories", type: "github_search", url: "https://api.github.com/search/repositories", category: "dev_tools", organization: null, pollIntervalMin: 360, config: { minStars: 200, createdWithinDays: 14 } },
  { slug: "github-changelog", name: "GitHub Changelog", type: "rss", url: "https://github.blog/changelog/feed/", category: "dev_tools", organization: "GitHub", pollIntervalMin: 240 },
  { slug: "simon-willison", name: "Simon Willison's Weblog", type: "rss", url: "https://simonwillison.net/atom/everything/", category: "dev_tools", organization: null, pollIntervalMin: 180 },

  // ── Emerging: agents, MCP, tool use ────────────────────────────────────────
  { slug: "github-mcp-repos", name: "GitHub: new MCP repositories", type: "github_search", url: "https://api.github.com/search/repositories", category: "emerging", organization: null, pollIntervalMin: 360, config: { query: "topic:mcp", minStars: 30, createdWithinDays: 14 } },
  { slug: "github-agent-repos", name: "GitHub: new AI agent repositories", type: "github_search", url: "https://api.github.com/search/repositories", category: "emerging", organization: null, pollIntervalMin: 360, config: { query: "topic:ai-agents", minStars: 50, createdWithinDays: 14 } },
  {
    slug: "agent-infra-releases",
    name: "Releases: agent & MCP infrastructure",
    type: "github_releases",
    url: "https://api.github.com",
    category: "emerging",
    organization: null,
    pollIntervalMin: 360,
    config: {
      repos: [
        "modelcontextprotocol/typescript-sdk",
        "modelcontextprotocol/python-sdk",
        "openai/openai-agents-python",
        "langchain-ai/langgraph",
        "vllm-project/vllm",
        "ollama/ollama",
        "huggingface/transformers",
      ],
    },
  },

  // ── Research ───────────────────────────────────────────────────────────────
  { slug: "arxiv-cs-ai", name: "arXiv cs.AI", type: "arxiv", url: "https://export.arxiv.org/api/query?search_query=cat:cs.AI&sortBy=submittedDate&sortOrder=descending&max_results=100", category: "research", organization: null, pollIntervalMin: 360 },
  { slug: "arxiv-cs-lg", name: "arXiv cs.LG", type: "arxiv", url: "https://export.arxiv.org/api/query?search_query=cat:cs.LG&sortBy=submittedDate&sortOrder=descending&max_results=100", category: "research", organization: null, pollIntervalMin: 360 },
  { slug: "arxiv-cs-cl", name: "arXiv cs.CL", type: "arxiv", url: "https://export.arxiv.org/api/query?search_query=cat:cs.CL&sortBy=submittedDate&sortOrder=descending&max_results=100", category: "research", organization: null, pollIntervalMin: 360 },
  { slug: "arxiv-cs-se", name: "arXiv cs.SE", type: "arxiv", url: "https://export.arxiv.org/api/query?search_query=cat:cs.SE&sortBy=submittedDate&sortOrder=descending&max_results=50", category: "research", organization: null, pollIntervalMin: 720 },

  // ── Infrastructure ─────────────────────────────────────────────────────────
  { slug: "cloudflare-blog", name: "Cloudflare Blog", type: "rss", url: "https://blog.cloudflare.com/rss/", category: "infrastructure", organization: "Cloudflare", pollIntervalMin: 120 },
  { slug: "cloudflare-changelog", name: "Cloudflare Developer Changelog", type: "rss", url: "https://developers.cloudflare.com/changelog/rss/index.xml", category: "infrastructure", organization: "Cloudflare", pollIntervalMin: 180 },
  { slug: "aws-whats-new", name: "AWS What's New", type: "rss", url: "https://aws.amazon.com/about-aws/whats-new/recent/feed/", category: "infrastructure", organization: "AWS", pollIntervalMin: 240 },
  { slug: "gcp-release-notes", name: "Google Cloud release notes", type: "rss", url: "https://docs.cloud.google.com/feeds/gcp-release-notes.xml", category: "infrastructure", organization: "Google Cloud", pollIntervalMin: 360 },
];
