/**
 * Cheap deterministic filters applied before any model call. They remove
 * obvious noise and old backlog so the model budget goes to plausible items.
 */
export interface PrefilterInput {
  title: string;
  content: string;
  sourceType: string;
  publishedAt: string | null;
  fetchedAt: string;
  metrics: Record<string, number>;
}

export type PrefilterResult = { pass: true } | { pass: false; reason: string };

const SPAM_PATTERNS = /\b(crack(ed)?|keygen|cheat(s)?|hack(ed)? (account|apk)|free (premium|robux|v-?bucks)|unlock(er)? premium|mod apk|bypass (license|activation)|account generator)\b/i;
const SEMVER = /\bv?(\d+)\.(\d+)\.(\d+)(?![.\d])/;

export function prefilter(item: PrefilterInput, now: Date, maxAgeDays: number): PrefilterResult {
  const dateRef = item.publishedAt ?? item.fetchedAt;
  const ageDays = (now.getTime() - Date.parse(dateRef)) / 86400_000;
  if (item.publishedAt && ageDays > maxAgeDays) return { pass: false, reason: `older than ${maxAgeDays} days` };

  if (SPAM_PATTERNS.test(item.title) || SPAM_PATTERNS.test(item.content.slice(0, 500))) return { pass: false, reason: "spam pattern" };

  if (item.sourceType === "github_search") {
    if (item.content.trim().length < 20) return { pass: false, reason: "repository has no description" };
  }

  if (item.sourceType === "github_releases") {
    const m = item.title.match(SEMVER);
    // Patch releases are almost always bug fixes; keep them only if they mention security.
    if (m && m[3] !== "0" && !/security|cve-\d|vulnerab/i.test(item.content)) return { pass: false, reason: "patch release" };
  }
  return { pass: true };
}
