import { z } from "zod";
import { generateStructured, type AiRunner } from "../ai/provider";
import { truncate } from "../lib/text";

export const TRIAGE_PROMPT_VERSION = "triage-v1";

export interface TriageInput {
  id: number;
  source: string;
  sourceCategory: string;
  title: string;
  excerpt: string;
  metrics: Record<string, number>;
}

export const TriageDecisionSchema = z.object({
  id: z.number().int(),
  relevant: z.boolean().describe("About software, AI, developer tools, infrastructure or computing research"),
  substantive: z.boolean().describe("Describes a concrete new release, capability, technique, result or project — not marketing, hiring, events, opinion or a minor fix"),
  priority: z.number().int().min(0).max(10).describe("How likely this is an important development for a developer tracking the technology frontier"),
  reason: z.string().max(300),
});
export const TriageResponseSchema = z.object({ decisions: z.array(TriageDecisionSchema) });
export type TriageDecision = z.infer<typeof TriageDecisionSchema>;

const SYSTEM = `You screen a stream of technology news, repositories, releases and papers for a developer who wants to discover genuinely important technical developments early.

For each item decide:
- relevant: is it about software, AI/ML, developer tools, cloud/infrastructure, security or computing research?
- substantive: does it describe something concrete and new (a release, capability, technique, benchmark result, open-source project, paper)? Mark false for marketing fluff, hiring, events/webinars, funding news without technical content, listicles, opinion pieces with nothing new, routine bug-fix releases, and spam or low-effort repositories (e.g. "awesome lists", course notes, wrappers that only rename an API, credential or piracy tools).
- priority 0-10: 0-3 routine/noise, 4-5 mildly interesting, 6-7 notable new capability, 8-10 likely important across the industry. Popularity alone (stars, points) does not justify a high priority; novelty and technical substance do.
- reason: one short sentence.

Judge only from the text given. Do not assume facts that are not shown. Return a decision for every id.`;

export function buildTriageMessages(items: TriageInput[]) {
  const body = items
    .map((it) => {
      const metrics = Object.entries(it.metrics).map(([k, v]) => `${k}=${v}`).join(", ");
      return [`### id: ${it.id}`, `source: ${it.source} (${it.sourceCategory})`, `title: ${it.title}`, metrics ? `signals: ${metrics}` : "", `text: ${truncate(it.excerpt.replace(/\s+/g, " "), 700) || "(none)"}`]
        .filter(Boolean)
        .join("\n");
    })
    .join("\n\n");
  return [
    { role: "system" as const, content: SYSTEM },
    { role: "user" as const, content: `Items:\n\n${body}\n\nReturn JSON: {"decisions": [{"id", "relevant", "substantive", "priority", "reason"}, ...]}` },
  ];
}

export async function triageItems(
  ai: AiRunner,
  db: D1Database,
  model: string,
  items: TriageInput[],
  extra?: Record<string, unknown>,
): Promise<Map<number, TriageDecision>> {
  const res = await generateStructured(ai, db, {
    stage: "triage",
    model,
    subject: items.map((i) => i.id).join(","),
    messages: buildTriageMessages(items),
    schema: TriageResponseSchema,
    schemaName: "triage_decisions",
    maxTokens: 120 + items.length * 90,
    temperature: 0,
    extra,
  });
  const wanted = new Set(items.map((i) => i.id));
  const map = new Map<number, TriageDecision>();
  for (const d of res.decisions) if (wanted.has(d.id) && !map.has(d.id)) map.set(d.id, d);
  return map;
}
