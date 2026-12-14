export const LLM_DIMENSIONS = ["novelty", "technical_significance", "practical_usefulness", "potential_impact", "emerging_relevance"] as const;
export type LlmDimension = (typeof LLM_DIMENSIONS)[number];
export type Dimension = LlmDimension | "adoption";

export interface DimensionScore {
  dimension: Dimension;
  value: number;
  rationale: string;
  method: "llm" | "computed" | "llm+computed";
}

/**
 * Weights for the composite score. Adoption (popularity) is deliberately the
 * lowest so that a popular announcement cannot outrank a genuinely new capability.
 */
export const WEIGHTS: Record<Dimension, number> = {
  novelty: 0.2,
  technical_significance: 0.25,
  practical_usefulness: 0.2,
  potential_impact: 0.15,
  emerging_relevance: 0.1,
  adoption: 0.1,
};

export interface AdoptionSignals {
  /** Max GitHub stars among items reporting this discovery. */
  stars: number;
  /** Max HN points among items reporting this discovery. */
  hnPoints: number;
  hnComments: number;
  /** Number of distinct sources that reported it (including the primary). */
  distinctSources: number;
}

const clamp = (v: number, lo = 0, hi = 10) => Math.min(hi, Math.max(lo, v));
const round1 = (v: number) => Math.round(v * 10) / 10;

/** Log-scaled adoption score from observable signals. 0 means "no signal", not "unpopular". */
export function adoptionScore(s: AdoptionSignals): DimensionScore {
  const starsC = s.stars > 0 ? (Math.log10(s.stars + 1) / Math.log10(20_000)) * 10 : 0; // 20k stars → 10
  const hnC = s.hnPoints > 0 ? (Math.log10(s.hnPoints + 1) / Math.log10(1_000)) * 10 : 0; // 1k points → 10
  const breadth = Math.max(0, s.distinctSources - 1) * 1.5;
  const value = round1(clamp(Math.max(starsC, hnC) + breadth));
  const parts: string[] = [];
  if (s.stars) parts.push(`${s.stars} GitHub stars`);
  if (s.hnPoints) parts.push(`${s.hnPoints} HN points / ${s.hnComments} comments`);
  parts.push(`reported by ${s.distinctSources} independent source${s.distinctSources === 1 ? "" : "s"}`);
  const rationale = s.stars || s.hnPoints || s.distinctSources > 1
    ? `Computed from ${parts.join(", ")} (log-scaled, capped at 10).`
    : "No adoption signals yet (normal for papers and official blog posts; this is not a negative judgement).";
  return { dimension: "adoption", value, rationale, method: "computed" };
}

/**
 * Lowers novelty when many recent discoveries share this one's topics
 * (e.g. the fifth agent framework this month). Returns the adjusted score.
 */
export function applyNoveltyPenalty(llm: DimensionScore, similarRecent: number): DimensionScore {
  if (similarRecent <= 0) return llm;
  const penalty = Math.min(3, similarRecent * 0.5);
  return {
    dimension: "novelty",
    value: round1(clamp(llm.value - penalty)),
    rationale: `${llm.rationale} Adjusted −${penalty} because ${similarRecent} other discover${similarRecent === 1 ? "y" : "ies"} in the last 30 days share at least two of its topics.`,
    method: "llm+computed",
  };
}

export function compositeScore(scores: DimensionScore[]): number {
  let total = 0;
  for (const s of scores) total += (WEIGHTS[s.dimension] ?? 0) * s.value;
  return round1(total);
}

/**
 * A breakthrough needs a genuinely new capability, not just a high total:
 * high novelty AND high technical significance, at least medium confidence,
 * and a verified statement of what happened.
 */
export function isBreakthrough(scores: DimensionScore[], confidence: "low" | "medium" | "high", whatHappenedVerified: boolean): boolean {
  const get = (d: Dimension) => scores.find((s) => s.dimension === d)?.value ?? 0;
  return get("novelty") >= 8 && get("technical_significance") >= 8 && confidence !== "low" && whatHappenedVerified;
}
