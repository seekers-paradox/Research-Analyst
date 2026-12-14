import type { CollectMessage } from "./pipeline/collect";

export interface Env {
  DB: D1Database;
  COLLECT_QUEUE: Queue<CollectMessage>;
  USER_AGENT: string;
  SOURCE_FAILURE_PAUSE_THRESHOLD: string;
  ADMIN_TOKEN?: string;
  GITHUB_TOKEN?: string;
}
