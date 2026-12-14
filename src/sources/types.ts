export const SOURCE_TYPES = ["rss", "arxiv", "hn", "github_search", "github_releases"] as const;
export type SourceType = (typeof SOURCE_TYPES)[number];

export const SOURCE_CATEGORIES = ["ai_labs", "dev_tools", "research", "infrastructure", "emerging"] as const;
export type SourceCategory = (typeof SOURCE_CATEGORIES)[number];

export interface SourceRow {
  id: number;
  slug: string;
  name: string;
  type: SourceType;
  url: string;
  category: SourceCategory;
  organization: string | null;
  config_json: string;
  enabled: number;
  poll_interval_min: number;
  last_polled_at: string | null;
  last_success_at: string | null;
  last_status: string | null;
  last_error: string | null;
  last_item_count: number | null;
  etag: string | null;
  last_modified: string | null;
  consecutive_failures: number;
  paused_reason: string | null;
}

/** What every connector produces. Facts here come only from the source. */
export interface NormalizedItem {
  externalId: string;
  url: string;
  title: string;
  author?: string | null;
  /** Raw date value exactly as the source supplied it; validated later. */
  publishedRaw?: string | number | null;
  /** Plain text (HTML already stripped). */
  content: string;
  metrics?: Record<string, number>;
  /** Discussion thread for a linked article (e.g. HN comments page). */
  discussionUrl?: string | null;
}

export interface FetchContext {
  userAgent: string;
  githubToken?: string;
  etag: string | null;
  lastModified: string | null;
  now: Date;
}

export interface ConnectorResult {
  notModified: boolean;
  items: NormalizedItem[];
  etag?: string | null;
  lastModified?: string | null;
  /** Non-fatal per-sub-request errors (e.g. one repo in a watchlist failed). */
  errors?: string[];
}

export interface Connector {
  type: SourceType;
  fetch(source: SourceRow, config: Record<string, unknown>, ctx: FetchContext): Promise<ConnectorResult>;
}
