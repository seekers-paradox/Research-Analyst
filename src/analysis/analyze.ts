import { z } from "zod";
import { generateStructured, type AiRunner } from "../ai/provider";

export const ANALYSIS_PROMPT_VERSION = "analysis-v1";

export const DISCOVERY_CATEGORIES = [
  "ai_models",
  "ai_agents",
  "developer_tools",
  "infrastructure",
  "research",
  "security",
  "data",
  "other",
] as const;

export const OPPORTUNITY_TYPES = ["replace_service", "automate_workflow", "reduce_cost", "new_product", "combination"] as const;

const Evidenced = z.object({
  text: z.string().min(1).max(1500),
  evidence: z.array(z.string().max(400)).max(4).describe("Verbatim quotes copied exactly from the SOURCE TEXT that support this statement; empty if the source does not state it"),
});

const Score = z.object({
  score: z.number().int().min(0).max(10),
  rationale: z.string().min(1).max(500),
});

export const AnalysisSchema = z.object({
  is_substantive: z.boolean().describe("false if, after reading, this contains no concrete new technical development"),
  title: z.string().min(1).max(160).describe("Specific, plain title of the development (no hype words)"),
  category: z.enum(DISCOVERY_CATEGORIES),
  organization: z.string().max(120).nullable().describe("Company, lab, project or developer behind it, only if named in the source"),
  what_happened: Evidenced,
  simple_explanation: z.string().min(1).max(1500).describe("Explain it to someone learning software engineering, with one concrete practical example"),
  problem: Evidenced.describe("The problem this addresses"),
  previous_limitation: Evidenced.describe("What was hard or impossible before"),
  new_capability: Evidenced.describe("What is now possible that was not before"),
  how_it_works: Evidenced.describe("Technical explanation of the mechanism"),
  why_it_matters: z.string().min(1).max(1500).describe("Your analysis of significance; this is opinion, not a factual claim"),
  key_facts: z.array(z.object({ fact: z.string().max(400), evidence: z.string().max(400) })).max(8).describe("Concrete facts (numbers, benchmarks, availability, pricing, versions), each with ONE verbatim supporting quote"),
  applications: z.array(z.string().max(300)).max(6),
  limitations: z.array(Evidenced).max(6).describe("Known limitations or caveats; quote the source when it states them, otherwise leave evidence empty"),
  learn_next: z.array(z.string().max(200)).max(5).describe("Concepts or skills a developer should learn to use this"),
  tags: z.array(z.string().max(40)).min(1).max(8).describe("Lower-case technical topics, 1-3 words each, e.g. 'tool calling', 'vector search', 'wasm'"),
  scores: z.object({
    novelty: Score.describe("0-3 incremental/me-too, 4-6 notable improvement, 7-8 new approach, 9-10 first-of-its-kind capability"),
    technical_significance: Score.describe("0-3 config/UI change, 4-6 meaningful feature or perf gain, 7-8 new capability class, 9-10 changes what is technically feasible"),
    practical_usefulness: Score.describe("Can an individual developer use this soon? 0 = not usable, 10 = usable today, broadly applicable"),
    potential_impact: Score.describe("Breadth of impact on how software is built or run if it succeeds"),
    emerging_relevance: Score.describe("Relevance to emerging areas: AI agents, tool use/MCP, inference infrastructure, edge computing, developer automation"),
  }),
  confidence: z.enum(["low", "medium", "high"]).describe("How well the SOURCE TEXT supports your analysis; low if it is a short summary or vague"),
  confidence_reason: z.string().max(300),
  opportunities: z
    .array(
      z.object({
        title: z.string().max(120),
        opportunity_type: z.enum(OPPORTUNITY_TYPES),
        problem: z.string().max(500),
        target_user: z.string().max(200),
        solution: z.string().max(700),
        technologies: z.array(z.string().max(60)).max(8),
        mvp_scope: z.string().max(600),
        difficulty: z.enum(["S", "M", "L"]),
        limitations: z.string().max(400),
      }),
    )
    .max(3)
    .describe("0-3 concrete build ideas. Return [] if nothing genuinely useful follows from this development."),
});
export type Analysis = z.infer<typeof AnalysisSchema>;

export interface AnalysisInput {
  title: string;
  url: string;
  source: string;
  sourceOrganization: string | null;
  publishedAt: string | null;
  metrics: Record<string, number>;
  text: string;
  /** True when we only have a short feed summary, not the full article. */
  summaryOnly: boolean;
}

const SYSTEM = `You are a senior engineer and technology analyst. You explain new technical developments to a developer who is learning software engineering and AI infrastructure, and who wants to understand what is changing and what they could build.

Rules — follow them strictly:
1. Use ONLY the SOURCE TEXT for facts. Never add release dates, numbers, benchmark results, prices, capabilities, people or citations that are not in it. Your general knowledge may be used to EXPLAIN concepts, never to assert facts about this development.
2. Every "evidence" entry must be copied character-for-character from the SOURCE TEXT (a full sentence or clause of at least 5 words). Quotes are checked automatically; invented or paraphrased quotes are discarded and lower your credibility.
3. If the source does not say something (e.g. what the previous limitation was), you may infer it, but then leave "evidence" empty so it is shown as your inference.
4. Do not confuse popularity with innovation. A popular announcement is not automatically important; score the substance.
5. Be concrete and plain. No marketing language. Prefer short paragraphs and practical examples.
6. If the item turns out to contain no concrete technical development, set is_substantive to false and keep the other fields minimal.
7. Build ideas must be specific, realistic for a small team, and actually enabled or made cheaper by this development. Returning none is fine.`;

export function buildAnalysisMessages(input: AnalysisInput) {
  const metrics = Object.entries(input.metrics).map(([k, v]) => `${k}=${v}`).join(", ");
  const header = [
    `Title: ${input.title}`,
    `URL: ${input.url}`,
    `Source: ${input.source}${input.sourceOrganization ? ` (published by ${input.sourceOrganization})` : ""}`,
    `Published: ${input.publishedAt ?? "unknown"}`,
    metrics ? `Signals: ${metrics}` : "",
    input.summaryOnly ? "Note: only a short summary is available; reflect that in confidence." : "",
  ]
    .filter(Boolean)
    .join("\n");
  return [
    { role: "system" as const, content: SYSTEM },
    { role: "user" as const, content: `${header}\n\nSOURCE TEXT:\n"""\n${input.text}\n"""\n\nAnalyse this development and return the JSON object.` },
  ];
}

export async function analyzeItem(
  ai: AiRunner,
  db: D1Database,
  model: string,
  subject: string,
  input: AnalysisInput,
  extra?: Record<string, unknown>,
): Promise<Analysis> {
  return generateStructured(ai, db, {
    stage: "analysis",
    model,
    subject,
    messages: buildAnalysisMessages(input),
    schema: AnalysisSchema,
    schemaName: "discovery_analysis",
    maxTokens: 4000,
    temperature: 0.2,
    extra,
  });
}
