import type { CollectMessage } from "./pipeline/collect";
import type { AnalyzeMessage } from "./pipeline/analysis";
import type { BriefingParams } from "./briefing/run";

export interface Env {
  DB: D1Database;
  AI: Ai;
  COLLECT_QUEUE: Queue<CollectMessage>;
  ANALYZE_QUEUE: Queue<AnalyzeMessage>;
  BRIEFING_WORKFLOW: Workflow<BriefingParams>;
  USER_AGENT: string;
  SOURCE_FAILURE_PAUSE_THRESHOLD: string;
  /** "true" to let the cron tick spend Workers AI budget. Off by default. */
  ANALYSIS_ENABLED: string;
  TRIAGE_MODEL: string;
  ANALYSIS_MODEL: string;
  ANALYSIS_REASONING_EFFORT?: string;
  TRIAGE_DAILY_LIMIT: string;
  ANALYSIS_DAILY_LIMIT: string;
  TRIAGE_MIN_PRIORITY: string;
  ANALYSIS_MAX_AGE_DAYS: string;
  /** IANA time zone used to display dates in the dashboard. */
  DISPLAY_TIMEZONE?: string;
  /** Minimum composite score for the daily briefing. */
  BRIEFING_MIN_SCORE: string;
  /** Public URL of the dashboard, used for links in briefings/notifications (optional). */
  PUBLIC_BASE_URL?: string;
  ADMIN_TOKEN?: string;
  GITHUB_TOKEN?: string;
}
