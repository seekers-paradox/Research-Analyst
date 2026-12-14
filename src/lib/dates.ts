/** Tolerated clock skew for "future" publication dates. */
const MAX_FUTURE_SKEW_MS = 60 * 60 * 1000;
/** Anything older than this is not a plausible publication date for a feed item. */
const MIN_YEAR = 1995;

export interface ValidatedDate {
  publishedAt: string | null;
  confidence: "source" | "missing";
  /** Why a source-supplied value was rejected, if it was. */
  rejected?: string;
}

/**
 * Validates a publication date taken from source metadata. Dates are never
 * inferred: an unparseable, implausible or future value becomes `missing`.
 */
export function validatePublishedAt(raw: string | number | null | undefined, now = new Date()): ValidatedDate {
  if (raw === null || raw === undefined || raw === "") return { publishedAt: null, confidence: "missing" };
  const d = typeof raw === "number" ? new Date(raw) : new Date(String(raw).trim());
  if (Number.isNaN(d.getTime())) {
    return { publishedAt: null, confidence: "missing", rejected: `unparseable: ${String(raw).slice(0, 60)}` };
  }
  if (d.getTime() > now.getTime() + MAX_FUTURE_SKEW_MS) {
    return { publishedAt: null, confidence: "missing", rejected: `future: ${d.toISOString()}` };
  }
  if (d.getUTCFullYear() < MIN_YEAR) {
    return { publishedAt: null, confidence: "missing", rejected: `implausible: ${d.toISOString()}` };
  }
  return { publishedAt: d.toISOString(), confidence: "source" };
}

export function isoNow(now = new Date()): string {
  return now.toISOString();
}

export function hoursAgoIso(hours: number, now = new Date()): string {
  return new Date(now.getTime() - hours * 3600_000).toISOString();
}
