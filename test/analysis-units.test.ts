import { env } from "cloudflare:test";
import { describe, expect, it } from "vitest";
import { z } from "zod";
import { extractJson, generateStructured, ModelOutputError, readModelOutput } from "../src/ai/provider";
import { extractArticleText, robotsAllows } from "../src/analysis/article";
import { buildEvidenceIndex, quoteIsSupported } from "../src/analysis/evidence";
import { checkAllClaims, normalizeTag, slugify } from "../src/analysis/persist";
import { prefilter } from "../src/analysis/prefilter";
import { adoptionScore, applyNoveltyPenalty, compositeScore, isBreakthrough, WEIGHTS, type DimensionScore } from "../src/analysis/scoring";
import { fakeAi, sampleAnalysis, SOURCE_TEXT } from "./fixtures/ai";

describe("model output handling", () => {
  it("reads chat-completions and legacy shapes", () => {
    expect(readModelOutput({ choices: [{ message: { content: "{}" }, finish_reason: "stop" }], usage: { prompt_tokens: 5, completion_tokens: 2 } })).toMatchObject({ text: "{}", inputTokens: 5, outputTokens: 2 });
    expect(readModelOutput({ response: { a: 1 } }).text).toBe('{"a":1}');
    expect(() => readModelOutput({ foo: 1 })).toThrow(ModelOutputError);
  });
  it("extracts JSON from fences and surrounding prose", () => {
    expect(extractJson('```json\n{"a":1}\n```')).toEqual({ a: 1 });
    expect(extractJson('Sure! Here it is: {"a":[1,2]} Hope that helps')).toEqual({ a: [1, 2] });
    expect(() => extractJson("no json here")).toThrow(ModelOutputError);
  });
});

describe("generateStructured", () => {
  const schema = z.object({ answer: z.number() });
  const base = { stage: "triage" as const, model: "@cf/test/model", subject: "t", messages: [{ role: "user" as const, content: "q" }], schema, schemaName: "s", maxTokens: 100 };

  it("sends a JSON schema and records a successful call", async () => {
    const { ai, calls } = fakeAi(() => ({ answer: 42 }));
    expect(await generateStructured(ai, env.DB, { ...base, subject: "ok-1" })).toEqual({ answer: 42 });
    expect(calls[0]!.inputs.response_format).toMatchObject({ type: "json_schema", json_schema: { name: "s" } });
    expect(calls[0]!.inputs.response_format.json_schema.schema.properties.answer.type).toBe("number");
    const row = await env.DB.prepare("SELECT * FROM ai_calls WHERE subject = 'ok-1'").first<any>();
    expect(row).toMatchObject({ status: "ok", input_tokens: 1000, output_tokens: 200 });
  });

  it("repairs once by feeding back validation errors", async () => {
    const { ai, calls } = fakeAi((_m, _i, n) => (n === 1 ? { answer: "nope" } : { answer: 1 }));
    expect(await generateStructured(ai, env.DB, { ...base, subject: "repair" })).toEqual({ answer: 1 });
    expect(calls).toHaveLength(2);
    expect(calls[1]!.inputs.messages.at(-1).content).toMatch(/rejected.*answer/);
    const { results } = await env.DB.prepare("SELECT status FROM ai_calls WHERE subject = 'repair' ORDER BY id").all<any>();
    expect(results.map((r) => r.status)).toEqual(["invalid_output", "ok"]);
  });

  it("gives up after the repair attempt", async () => {
    const { ai } = fakeAi(() => "not json");
    await expect(generateStructured(ai, env.DB, base)).rejects.toBeInstanceOf(ModelOutputError);
  });

  it("records and rethrows binding errors (for queue retry)", async () => {
    const { ai } = fakeAi(() => new Error("3040: capacity exceeded"));
    await expect(generateStructured(ai, env.DB, { ...base, subject: "err" })).rejects.toThrow("capacity");
    expect((await env.DB.prepare("SELECT status, error FROM ai_calls WHERE subject = 'err'").first<any>())).toMatchObject({ status: "error", error: expect.stringContaining("capacity") });
  });
});

describe("evidence verification", () => {
  const idx = buildEvidenceIndex("Title", SOURCE_TEXT);
  it("accepts verbatim quotes regardless of case, punctuation and whitespace", () => {
    expect(quoteIsSupported(idx, "sandboxes START in under 10   milliseconds")).toBe(true);
    expect(quoteIsSupported(idx, "“Sandboxes cannot yet access GPUs.”")).toBe(true);
  });
  it("rejects fabricated, paraphrased, too-short or partial-word quotes", () => {
    expect(quoteIsSupported(idx, "Supports up to 500 concurrent sandboxes per account")).toBe(false);
    expect(quoteIsSupported(idx, "Sandboxes boot in less than 10 milliseconds")).toBe(false);
    expect(quoteIsSupported(idx, "open beta")).toBe(false);
    expect(quoteIsSupported(idx, "andboxes start in under")).toBe(false);
  });
  it("checkAllClaims verifies fields, keeps unquoted inferences as unverified, drops unverifiable facts", () => {
    const { claims, droppedFacts } = checkAllClaims({ title: "t", content_excerpt: SOURCE_TEXT, full_text: null }, sampleAnalysis());
    expect(droppedFacts).toBe(1);
    expect(claims.filter((c) => c.field === "key_fact").map((c) => c.text)).toEqual(["Start time under 10 ms"]);
    expect(claims.find((c) => c.text === "May be costly at scale")).toMatchObject({ verified: false, quote: null });
    expect(claims.filter((c) => c.field !== "limitation" && c.field !== "key_fact").every((c) => c.verified)).toBe(true);
  });
});

describe("scoring", () => {
  const llm = (v: number): DimensionScore[] =>
    (["novelty", "technical_significance", "practical_usefulness", "potential_impact", "emerging_relevance"] as const).map((d) => ({ dimension: d, value: v, rationale: "r", method: "llm" }));

  it("weights sum to 1 and adoption has the lowest weight", () => {
    expect(Object.values(WEIGHTS).reduce((a, b) => a + b, 0)).toBeCloseTo(1);
    expect(Math.min(...Object.values(WEIGHTS))).toBe(WEIGHTS.adoption);
  });
  it("adoption is log-scaled, explains itself, and 0 with no signal", () => {
    expect(adoptionScore({ stars: 0, hnPoints: 0, hnComments: 0, distinctSources: 1 })).toMatchObject({ value: 0, rationale: expect.stringContaining("not a negative") });
    expect(adoptionScore({ stars: 20_000, hnPoints: 0, hnComments: 0, distinctSources: 1 }).value).toBe(10);
    const s = adoptionScore({ stars: 0, hnPoints: 100, hnComments: 40, distinctSources: 3 });
    expect(s.value).toBeCloseTo(9.7, 1);
    expect(s.rationale).toContain("100 HN points");
  });
  it("popularity cannot make a me-too announcement outrank a genuine novelty", () => {
    const popular = [...llm(3), adoptionScore({ stars: 50_000, hnPoints: 2000, hnComments: 900, distinctSources: 5 })];
    const novel = [...llm(7), adoptionScore({ stars: 0, hnPoints: 0, hnComments: 0, distinctSources: 1 })];
    expect(compositeScore(novel)).toBeGreaterThan(compositeScore(popular));
  });
  it("novelty penalty for crowded topics is capped and explained", () => {
    const p = applyNoveltyPenalty({ dimension: "novelty", value: 8, rationale: "x", method: "llm" }, 10);
    expect(p).toMatchObject({ value: 5, method: "llm+computed", rationale: expect.stringContaining("10 other discoveries") });
  });
  it("breakthrough requires novelty, significance, confidence and a verified statement", () => {
    expect(isBreakthrough(llm(9), "high", true)).toBe(true);
    expect(isBreakthrough(llm(9), "low", true)).toBe(false);
    expect(isBreakthrough(llm(9), "high", false)).toBe(false);
    expect(isBreakthrough(llm(7), "high", true)).toBe(false);
  });
});

describe("prefilter", () => {
  const now = new Date("2026-12-14T00:00:00Z");
  const base = { title: "acme/sdk v2.0.0", content: "Big new feature", sourceType: "rss", publishedAt: "2026-12-13T00:00:00Z", fetchedAt: "2026-12-13T00:00:00Z", metrics: {} };
  it("passes normal items and rejects old, spam, empty repos and plain patch releases", () => {
    expect(prefilter(base, now, 14).pass).toBe(true);
    expect(prefilter({ ...base, publishedAt: "2026-10-01T00:00:00Z" }, now, 14)).toEqual({ pass: false, reason: "older than 14 days" });
    expect(prefilter({ ...base, title: "Free Robux generator" }, now, 14).pass).toBe(false);
    expect(prefilter({ ...base, sourceType: "github_search", content: "" }, now, 14).pass).toBe(false);
    expect(prefilter({ ...base, sourceType: "github_releases", title: "acme/sdk v2.0.3", content: "fix typo" }, now, 14)).toEqual({ pass: false, reason: "patch release" });
    expect(prefilter({ ...base, sourceType: "github_releases", title: "acme/sdk v2.0.3", content: "Fixes CVE-2026-1234" }, now, 14).pass).toBe(true);
    expect(prefilter({ ...base, sourceType: "github_releases", title: "acme/sdk v2.1.0" }, now, 14).pass).toBe(true);
  });
});

describe("article helpers", () => {
  it("robots.txt: specific group wins, longest match wins", () => {
    const robots = "User-agent: *\nDisallow: /private\nAllow: /private/ok\n\nUser-agent: DailyFrontierRadar\nDisallow: /";
    expect(robotsAllows(robots, "Googlebot/2", "/blog/post")).toBe(true);
    expect(robotsAllows(robots, "Googlebot/2", "/private/x")).toBe(false);
    expect(robotsAllows(robots, "Googlebot/2", "/private/ok/y")).toBe(true);
    expect(robotsAllows(robots, "DailyFrontierRadar/0.1 (+https://x)", "/blog")).toBe(false);
    expect(robotsAllows("", "Any/1", "/x")).toBe(true);
  });
  it("extracts article text without navigation", () => {
    const html = "<html><body><nav>Menu</nav><article><h1>Big news</h1><p>Body text</p><footer>foot</footer></article></body></html>";
    expect(extractArticleText(html)).toBe("Big news\nBody text");
  });
});

describe("persist helpers", () => {
  it("slugify and normalizeTag", () => {
    expect(slugify("Durable Tool Sandboxes: Fast & Safe!", 42)).toBe("durable-tool-sandboxes-fast-safe-42");
    expect(normalizeTag(" Tool Calling ")).toBe("tool calling");
    expect(normalizeTag("x")).toBeNull();
  });
});
