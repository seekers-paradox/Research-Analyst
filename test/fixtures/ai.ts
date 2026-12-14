import type { AiRunner } from "../../src/ai/provider";
import type { Analysis } from "../../src/analysis/analyze";

export interface RecordedCall {
  model: string;
  inputs: Record<string, any>;
}

/** Fake Workers AI binding. `respond` returns either a value (JSON-encoded as content) or a raw string. */
export function fakeAi(respond: (model: string, inputs: Record<string, any>, n: number) => unknown) {
  const calls: RecordedCall[] = [];
  const ai: AiRunner = {
    async run(model, inputs) {
      calls.push({ model, inputs });
      const r = respond(model, inputs as Record<string, any>, calls.length);
      if (r instanceof Error) throw r;
      const content = typeof r === "string" ? r : JSON.stringify(r);
      return {
        id: "x", object: "chat.completion", created: 0, model,
        choices: [{ index: 0, message: { role: "assistant", content, refusal: null }, finish_reason: "stop", logprobs: null }],
        usage: { prompt_tokens: 1000, completion_tokens: 200, total_tokens: 1200 },
      };
    },
  };
  return { ai, calls };
}

export const SOURCE_TEXT =
  "Today we are launching Durable Tool Sandboxes, which let AI agents run untrusted tools in isolated environments. " +
  "Previously, developers had to provision a separate container for every tool call, which added seconds of latency. " +
  "Sandboxes start in under 10 milliseconds and are billed per millisecond of CPU time. " +
  "Each sandbox runs in a V8 isolate with a restricted filesystem. The feature is in open beta for all paid plans. " +
  "Sandboxes cannot yet access GPUs.";

export function sampleAnalysis(over: Partial<Analysis> = {}): Analysis {
  return {
    is_substantive: true,
    title: "Durable Tool Sandboxes run agent tools in isolates",
    category: "ai_agents",
    organization: "Example Cloud",
    what_happened: { text: "Example Cloud launched sandboxes for agent tools.", evidence: ["Today we are launching Durable Tool Sandboxes, which let AI agents run untrusted tools in isolated environments."] },
    simple_explanation: "Like a disposable kitchen for each recipe.",
    problem: { text: "Running untrusted tools safely is slow.", evidence: ["let AI agents run untrusted tools in isolated environments"] },
    previous_limitation: { text: "A container per tool call added latency.", evidence: ["developers had to provision a separate container for every tool call, which added seconds of latency"] },
    new_capability: { text: "Start isolated tool runs in milliseconds.", evidence: ["Sandboxes start in under 10 milliseconds"] },
    how_it_works: { text: "Each sandbox is a V8 isolate.", evidence: ["Each sandbox runs in a V8 isolate with a restricted filesystem."] },
    why_it_matters: "Cheap isolation makes per-call sandboxing practical.",
    key_facts: [
      { fact: "Start time under 10 ms", evidence: "Sandboxes start in under 10 milliseconds" },
      { fact: "Supports 500 concurrent sandboxes", evidence: "Supports up to 500 concurrent sandboxes per account" }, // fabricated
    ],
    applications: ["Code interpreter for agents"],
    limitations: [
      { text: "No GPU access", evidence: ["Sandboxes cannot yet access GPUs."] },
      { text: "May be costly at scale", evidence: [] },
    ],
    learn_next: ["V8 isolates"],
    tags: ["Tool Calling", "sandboxing", "ai agents", "x"],
    scores: {
      novelty: { score: 8, rationale: "New isolation approach for tools." },
      technical_significance: { score: 8, rationale: "Changes tool execution cost." },
      practical_usefulness: { score: 7, rationale: "Usable in beta." },
      potential_impact: { score: 7, rationale: "Broad for agents." },
      emerging_relevance: { score: 9, rationale: "Core agent infra." },
    },
    confidence: "high",
    confidence_reason: "Full announcement text.",
    opportunities: [
      {
        title: "Hosted code interpreter",
        opportunity_type: "replace_service",
        problem: "Code interpreters are expensive",
        target_user: "Agent developers",
        solution: "Run code in sandboxes",
        technologies: ["sandboxes", "workers"],
        mvp_scope: "Python-free JS interpreter API",
        difficulty: "M",
        limitations: "No GPU",
      },
    ],
    ...over,
  };
}
