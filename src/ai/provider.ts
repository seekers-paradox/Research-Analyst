import { z } from "zod";
import { errorMessage, log } from "../lib/log";

/** The subset of the Workers AI binding we use. Kept minimal so tests can supply a fake. */
export interface AiRunner {
  run(model: string, inputs: Record<string, unknown>): Promise<unknown>;
}

export type Stage = "triage" | "analysis" | "briefing";

export interface ChatMessage {
  role: "system" | "user" | "assistant";
  content: string;
}

export interface StructuredRequest<T extends z.ZodType> {
  stage: Stage;
  model: string;
  subject: string;
  messages: ChatMessage[];
  schema: T;
  schemaName: string;
  maxTokens: number;
  temperature?: number;
  /** Model-specific extras, e.g. { reasoning_effort: "none" }. */
  extra?: Record<string, unknown>;
}

export class ModelOutputError extends Error {
  override name = "ModelOutputError";
}

interface RawResult {
  text: string;
  inputTokens: number | null;
  outputTokens: number | null;
  finishReason: string | null;
}

/** Normalises the Workers AI output shapes (OpenAI chat-completions, or legacy `{ response }`). */
export function readModelOutput(out: unknown): RawResult {
  const o = (out ?? {}) as Record<string, any>;
  if (Array.isArray(o.choices)) {
    const choice = o.choices[0] ?? {};
    const content = choice.message?.content;
    return {
      text: typeof content === "string" ? content : content == null ? "" : JSON.stringify(content),
      inputTokens: o.usage?.prompt_tokens ?? null,
      outputTokens: o.usage?.completion_tokens ?? null,
      finishReason: choice.finish_reason ?? null,
    };
  }
  if ("response" in o) {
    const r = o.response;
    return {
      text: typeof r === "string" ? r : JSON.stringify(r),
      inputTokens: o.usage?.prompt_tokens ?? null,
      outputTokens: o.usage?.completion_tokens ?? null,
      finishReason: null,
    };
  }
  throw new ModelOutputError("unrecognised model output shape");
}

/** Extracts a JSON value from model text, tolerating code fences or prose around it. */
export function extractJson(text: string): unknown {
  const trimmed = text.trim();
  const fenced = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
  const candidate = fenced ? fenced[1]!.trim() : trimmed;
  try {
    return JSON.parse(candidate);
  } catch {
    const start = candidate.search(/[{[]/);
    const end = Math.max(candidate.lastIndexOf("}"), candidate.lastIndexOf("]"));
    if (start >= 0 && end > start) {
      try {
        return JSON.parse(candidate.slice(start, end + 1));
      } catch {
        /* fall through */
      }
    }
    throw new ModelOutputError("model output is not valid JSON");
  }
}

function formatIssues(err: z.ZodError): string {
  return err.issues
    .slice(0, 12)
    .map((i) => `${i.path.join(".") || "(root)"}: ${i.message}`)
    .join("; ");
}

/**
 * Calls a model with a JSON schema, validates the result with zod, and makes one
 * repair attempt (feeding the validation errors back) before giving up.
 * Every call is recorded in `ai_calls`.
 */
export async function generateStructured<T extends z.ZodType>(
  ai: AiRunner,
  db: D1Database,
  req: StructuredRequest<T>,
): Promise<z.infer<T>> {
  const jsonSchema = z.toJSONSchema(req.schema, { target: "draft-7" }) as Record<string, unknown>;
  let messages = req.messages;
  let lastError = "";

  for (let attempt = 0; attempt < 2; attempt++) {
    const started = Date.now();
    let raw: RawResult;
    try {
      const out = await ai.run(req.model, {
        messages,
        max_tokens: req.maxTokens,
        temperature: req.temperature ?? 0.2,
        response_format: { type: "json_schema", json_schema: { name: req.schemaName, schema: jsonSchema } },
        ...req.extra,
      });
      raw = readModelOutput(out);
    } catch (err) {
      await recordCall(db, req, "error", null, Date.now() - started, errorMessage(err));
      throw err;
    }
    const latency = Date.now() - started;

    let problem: string;
    try {
      const parsed = req.schema.safeParse(extractJson(raw.text));
      if (parsed.success) {
        await recordCall(db, req, "ok", raw, latency);
        return parsed.data;
      }
      problem = `JSON did not match the schema: ${formatIssues(parsed.error)}`;
    } catch (err) {
      problem = errorMessage(err);
    }
    if (raw.finishReason === "length") problem += " (output was truncated: be more concise)";
    lastError = problem;
    await recordCall(db, req, "invalid_output", raw, latency, problem);
    log("warn", "model output invalid", { stage: req.stage, model: req.model, subject: req.subject, attempt, problem });

    messages = [
      ...req.messages,
      { role: "assistant", content: raw.text.slice(0, 6000) },
      { role: "user", content: `Your previous answer was rejected: ${problem}. Reply again with only the corrected JSON object.` },
    ];
  }
  throw new ModelOutputError(`invalid model output after repair attempt: ${lastError}`);
}

async function recordCall(
  db: D1Database,
  req: { stage: Stage; model: string; subject: string },
  status: "ok" | "invalid_output" | "error",
  raw: RawResult | null,
  latencyMs: number,
  error?: string,
): Promise<void> {
  await db
    .prepare(
      `INSERT INTO ai_calls (stage, model, subject, status, input_tokens, output_tokens, latency_ms, error, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    )
    .bind(req.stage, req.model, req.subject, status, raw?.inputTokens ?? null, raw?.outputTokens ?? null, latencyMs, error?.slice(0, 1000) ?? null, new Date().toISOString())
    .run();
}

/** Number of model calls for a stage since UTC midnight (all statuses count against the budget). */
export async function callsToday(db: D1Database, stage: Stage, now = new Date()): Promise<number> {
  const midnight = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate())).toISOString();
  const row = await db.prepare("SELECT COUNT(*) AS n FROM ai_calls WHERE stage = ? AND created_at >= ?").bind(stage, midnight).first<{ n: number }>();
  return row?.n ?? 0;
}
