/**
 * Deterministic briefing selection. No model is involved in deciding *what*
 * goes into the briefing — only in writing about it.
 */

export const BRIEFING_MAX_ITEMS = 7;
/** Below this many items from the last 24 h, unbriefed items from 24–48 h may fill in. */
export const BRIEFING_TARGET_MIN = 5;
const PER_ORG_CAP = 2;
const PER_CATEGORY_CAP = 3;

export interface BriefingCandidate {
  id: number;
  slug: string;
  title: string;
  organization: string | null;
  category: string;
  publishedAt: string;
  score: number;
  tags: string[];
}

export interface Selection {
  /** Discovery ids in briefing order. */
  ids: number[];
  /** Subset of ids published 24–48 h before the window end (backfill). */
  older: number[];
  /** Why candidates were left out, for transparency/debugging. */
  skipped: { id: number; reason: string }[];
}

/** Dates are shown in the display time zone; the briefing date is the local calendar date at window end. */
export function briefingDate(windowEnd: Date, timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(windowEnd);
}

function isRepeat(c: BriefingCandidate, chosen: BriefingCandidate[]): BriefingCandidate | undefined {
  return chosen.find((s) => {
    const overlap = c.tags.filter((t) => s.tags.includes(t)).length;
    const sameOrg = !!c.organization && c.organization.toLowerCase() === s.organization?.toLowerCase();
    return overlap >= 3 || (overlap >= 2 && sameOrg);
  });
}

/**
 * Picks up to 7 discoveries: highest score first from the last 24 h, then (only
 * if fewer than 5) the best unbriefed items from 24–48 h. Caps items per
 * organisation and per category, and skips near-repeats of an already chosen
 * story. Returning fewer items — or none — is correct on a quiet day.
 */
export function selectForBriefing(candidates: BriefingCandidate[], windowEnd: Date): Selection {
  const start24 = windowEnd.getTime() - 24 * 3600_000;
  const byScore = (a: BriefingCandidate, b: BriefingCandidate) => b.score - a.score || Date.parse(b.publishedAt) - Date.parse(a.publishedAt);
  const recent = candidates.filter((c) => Date.parse(c.publishedAt) >= start24).sort(byScore);
  const older = candidates.filter((c) => Date.parse(c.publishedAt) < start24).sort(byScore);

  const chosen: BriefingCandidate[] = [];
  const olderIds: number[] = [];
  const skipped: Selection["skipped"] = [];
  const orgCount = new Map<string, number>();
  const catCount = new Map<string, number>();

  const consider = (c: BriefingCandidate, isOlder: boolean) => {
    if (chosen.length >= BRIEFING_MAX_ITEMS) return;
    if (isOlder && chosen.length >= BRIEFING_TARGET_MIN) return;
    const org = (c.organization ?? `#${c.id}`).toLowerCase();
    if ((orgCount.get(org) ?? 0) >= PER_ORG_CAP) return void skipped.push({ id: c.id, reason: `already ${PER_ORG_CAP} items from ${c.organization}` });
    if ((catCount.get(c.category) ?? 0) >= PER_CATEGORY_CAP) return void skipped.push({ id: c.id, reason: `already ${PER_CATEGORY_CAP} items in ${c.category}` });
    const rep = isRepeat(c, chosen);
    if (rep) return void skipped.push({ id: c.id, reason: `repeats "${rep.title}"` });
    chosen.push(c);
    if (isOlder) olderIds.push(c.id);
    orgCount.set(org, (orgCount.get(org) ?? 0) + 1);
    catCount.set(c.category, (catCount.get(c.category) ?? 0) + 1);
  };
  recent.forEach((c) => consider(c, false));
  older.forEach((c) => consider(c, true));
  return { ids: chosen.map((c) => c.id), older: olderIds, skipped };
}

/**
 * Candidates: analysed discoveries with a *source-confirmed* publication date in
 * the 48 h before windowEnd, at or above the score threshold, not low
 * confidence, and not included in any other day's briefing.
 */
export async function loadCandidates(db: D1Database, windowEnd: Date, date: string, minScore: number): Promise<BriefingCandidate[]> {
  const start48 = new Date(windowEnd.getTime() - 48 * 3600_000).toISOString();
  const { results } = await db
    .prepare(
      `SELECT d.id, d.slug, d.title, d.organization, d.category, d.published_at AS publishedAt, d.composite_score AS score,
         (SELECT group_concat(t.name, '|') FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = d.id) AS tags
       FROM discoveries d
       WHERE d.published_at IS NOT NULL AND d.published_at >= ? AND d.published_at < ?
         AND d.composite_score >= ? AND d.confidence != 'low'
         AND NOT EXISTS (SELECT 1 FROM briefing_items bi JOIN briefings b ON b.id = bi.briefing_id WHERE bi.discovery_id = d.id AND b.date != ?)`,
    )
    .bind(start48, windowEnd.toISOString(), minScore, date)
    .all<Omit<BriefingCandidate, "tags"> & { tags: string | null }>();
  return results.map((r) => ({ ...r, tags: r.tags ? r.tags.split("|") : [] }));
}
