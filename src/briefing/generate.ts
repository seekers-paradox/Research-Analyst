import { z } from "zod";
import { generateStructured, ModelOutputError, type AiRunner } from "../ai/provider";
import { errorMessage, log } from "../lib/log";

export const BRIEFING_PROMPT_VERSION = "briefing-v1";
/** The Big Picture is only written when there are enough items to generalise from. */
export const BIG_PICTURE_MIN_ITEMS = 3;

/** Stored analysis of one selected discovery: the only material the briefing writer sees. */
export interface BriefingSource {
  id: number;
  slug: string;
  title: string;
  organization: string | null;
  category: string;
  score: number;
  url: string;
  sourceName: string;
  whatHappened: string;
  newCapability: string;
  whyItMatters: string;
  applications: string[];
  learnNext: string[];
  tags: string[];
  opportunities: { title: string; problem: string; targetUser: string; solution: string; technologies: string[]; mvpScope: string; difficulty: string; limitations: string }[];
}

export interface BriefingItemContent {
  id: number;
  whyItMatters: string;
  newlyPossible: string;
  whatToLearn: string;
  whatToBuild: string;
}

export interface BuildOfDay {
  title: string;
  problem: string;
  targetUser: string;
  solution: string;
  technologies: string[];
  mvpScope: string;
  difficulty: string;
  whyToday: string;
  basedOn: number[];
}

export interface BriefingContent {
  items: BriefingItemContent[];
  bigPicture: { text: string; refs: number[] } | null;
  buildOfDay: BuildOfDay | null;
  generation: "model" | "fallback";
  error?: string;
}

const ItemSchema = z.object({
  id: z.number().int(),
  why_it_matters: z.string().min(1).max(700),
  newly_possible: z.string().min(1).max(500),
  what_to_learn: z.string().min(1).max(400),
  what_to_build: z.string().min(1).max(500),
});

export const BriefingSchema = z.object({
  items: z.array(ItemSchema),
  big_picture: z
    .object({
      text: z.string().min(1).max(1800),
      discovery_ids: z.array(z.number().int()).describe("ids of the discoveries this conclusion is drawn from"),
    })
    .nullable(),
  build_of_day: z
    .object({
      title: z.string().min(1).max(120),
      problem: z.string().max(500),
      target_user: z.string().max(200),
      solution: z.string().max(800),
      technologies: z.array(z.string().max(60)).max(8),
      mvp_scope: z.string().max(700),
      difficulty: z.enum(["S", "M", "L"]),
      why_today: z.string().max(500).describe("which of today's developments make this practical now"),
      based_on: z.array(z.number().int()).min(1).describe("ids of the discoveries it builds on"),
    })
    .nullable(),
});

const SYSTEM = `You write the evening technology briefing for a developer who is learning software engineering and AI infrastructure and wants to know what is changing and what to build next.

You receive analyses of today's selected developments. Rules:
1. Use ONLY the information provided. Do not add facts, numbers, dates, companies or claims that are not in the material.
2. For each item write, in 1–3 plain sentences each: why it matters, what is newly possible, what the reader should learn to use it, and something concrete they could build.
3. The Build of the Day: ONE practical project a single developer could build in 1–3 weeks, ideally combining two or more of today's developments. List the ids it builds on. If nothing is worth building, return null.
4. The Big Picture: what today's developments together suggest about the direction of technology. Only describe patterns actually supported by several items, and cite their ids. If the items are unrelated, say that honestly instead of inventing a theme. Return null if told there are too few items.
5. Be specific and calm. No hype, no marketing words, no exclamation marks.`;

function describe(s: BriefingSource): string {
  const opps = s.opportunities.map((o) => `  - ${o.title}: ${o.solution} (difficulty ${o.difficulty})`).join("\n");
  return [
    `### id ${s.id}: ${s.title}`,
    `organization: ${s.organization ?? "unknown"} · category: ${s.category} · score: ${s.score}`,
    `what happened: ${s.whatHappened}`,
    `new capability: ${s.newCapability}`,
    `why it matters (analysis): ${s.whyItMatters}`,
    s.applications.length ? `applications: ${s.applications.join("; ")}` : "",
    s.learnNext.length ? `to learn: ${s.learnNext.join("; ")}` : "",
    s.tags.length ? `topics: ${s.tags.join(", ")}` : "",
    opps ? `build ideas:\n${opps}` : "",
  ]
    .filter(Boolean)
    .join("\n");
}

export function buildBriefingMessages(sources: BriefingSource[]) {
  const bigPictureNote =
    sources.length >= BIG_PICTURE_MIN_ITEMS ? "Write the Big Picture." : `There are only ${sources.length} item(s): set big_picture to null.`;
  return [
    { role: "system" as const, content: SYSTEM },
    { role: "user" as const, content: `Today's selected developments:\n\n${sources.map(describe).join("\n\n")}\n\n${bigPictureNote}\nReturn the JSON object.` },
  ];
}

/** Briefing content built only from stored analyses — used when the model is unavailable or unusable. */
export function fallbackContent(sources: BriefingSource[], error?: string): BriefingContent {
  const items = sources.map(fallbackItem);
  const best = [...sources].sort((a, b) => b.score - a.score).find((s) => s.opportunities.length);
  const o = best?.opportunities[0];
  return {
    items,
    bigPicture: null,
    buildOfDay:
      best && o
        ? {
            title: o.title,
            problem: o.problem,
            targetUser: o.targetUser,
            solution: o.solution,
            technologies: o.technologies,
            mvpScope: o.mvpScope,
            difficulty: o.difficulty,
            whyToday: `Builds on: ${best.title}.`,
            basedOn: [best.id],
          }
        : null,
    generation: "fallback",
    error,
  };
}

function fallbackItem(s: BriefingSource): BriefingItemContent {
  const o = s.opportunities[0];
  return {
    id: s.id,
    whyItMatters: s.whyItMatters,
    newlyPossible: s.newCapability,
    whatToLearn: s.learnNext.length ? s.learnNext.join("; ") : "See the detail page.",
    whatToBuild: o ? `${o.title}: ${o.solution}` : s.applications[0] ?? "No specific build idea for this one.",
  };
}

/**
 * Writes the briefing with one model call. Output is constrained to the
 * selected discoveries: unknown ids are dropped, missing items fall back to
 * their stored analysis, and references must point at selected items.
 * Model-output failures fall back to stored content; binding errors are thrown
 * so the workflow step can retry.
 */
export async function generateBriefingContent(ai: AiRunner, db: D1Database, model: string, date: string, sources: BriefingSource[], extra?: Record<string, unknown>): Promise<BriefingContent> {
  if (!sources.length) return { items: [], bigPicture: null, buildOfDay: null, generation: "fallback" };
  let out: z.infer<typeof BriefingSchema>;
  try {
    out = await generateStructured(ai, db, {
      stage: "briefing",
      model,
      subject: date,
      messages: buildBriefingMessages(sources),
      schema: BriefingSchema,
      schemaName: "daily_briefing",
      maxTokens: 900 + sources.length * 350,
      temperature: 0.3,
      extra,
    });
  } catch (err) {
    if (err instanceof ModelOutputError) {
      log("warn", "briefing generation fell back to stored analyses", { date, error: errorMessage(err) });
      return fallbackContent(sources, errorMessage(err));
    }
    throw err;
  }

  const allowed = new Set(sources.map((s) => s.id));
  const byId = new Map(out.items.filter((i) => allowed.has(i.id)).map((i) => [i.id, i]));
  const items = sources.map((s) => {
    const i = byId.get(s.id);
    return i ? { id: s.id, whyItMatters: i.why_it_matters, newlyPossible: i.newly_possible, whatToLearn: i.what_to_learn, whatToBuild: i.what_to_build } : fallbackItem(s);
  });

  let bigPicture: BriefingContent["bigPicture"] = null;
  if (out.big_picture && sources.length >= BIG_PICTURE_MIN_ITEMS) {
    const refs = [...new Set(out.big_picture.discovery_ids.filter((id) => allowed.has(id)))];
    // A pattern needs support from at least two of today's items.
    if (refs.length >= 2) bigPicture = { text: out.big_picture.text, refs };
  }

  let buildOfDay: BuildOfDay | null = null;
  const b = out.build_of_day;
  if (b) {
    const basedOn = [...new Set(b.based_on.filter((id) => allowed.has(id)))];
    if (basedOn.length) {
      buildOfDay = { title: b.title, problem: b.problem, targetUser: b.target_user, solution: b.solution, technologies: b.technologies, mvpScope: b.mvp_scope, difficulty: b.difficulty, whyToday: b.why_today, basedOn };
    }
  }
  return { items, bigPicture, buildOfDay, generation: "model" };
}
