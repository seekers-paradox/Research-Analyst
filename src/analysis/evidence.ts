import { normalizeForCompare } from "../lib/text";

/** Minimum size of a quote for it to count as evidence (avoids trivially matching fragments). */
const MIN_QUOTE_CHARS = 15;
const MIN_QUOTE_WORDS = 3;

export interface EvidenceIndex {
  normalized: string;
}

export function buildEvidenceIndex(...texts: (string | null | undefined)[]): EvidenceIndex {
  return { normalized: " " + texts.filter(Boolean).map((t) => normalizeForCompare(t!)).join(" ") + " " };
}

/**
 * True if the quote appears in the source text, ignoring case, punctuation and
 * whitespace differences. Quotes shorter than 3 words / 15 chars never verify.
 */
export function quoteIsSupported(index: EvidenceIndex, quote: string): boolean {
  const q = normalizeForCompare(quote);
  if (q.length < MIN_QUOTE_CHARS || q.split(" ").length < MIN_QUOTE_WORDS) return false;
  return index.normalized.includes(" " + q + " ");
}

export interface EvidencedText {
  text: string;
  evidence: string[];
}

export interface CheckedClaim {
  field: string;
  text: string;
  quote: string | null;
  verified: boolean;
}

/** Checks one evidenced statement; returns the first supported quote, or the first quote marked unverified. */
export function checkClaim(index: EvidenceIndex, field: string, c: EvidencedText): CheckedClaim {
  const supported = c.evidence.find((q) => quoteIsSupported(index, q));
  if (supported) return { field, text: c.text, quote: supported, verified: true };
  return { field, text: c.text, quote: c.evidence[0] ?? null, verified: false };
}
