export class HttpError extends Error {
  constructor(
    message: string,
    readonly status: number,
    /** Seconds the server asked us to wait (Retry-After / rate-limit reset), if any. */
    readonly retryAfterSec?: number,
  ) {
    super(message);
    this.name = "HttpError";
  }
  get retryable(): boolean {
    return this.status === 0 || this.status === 408 || this.status === 429 || this.status >= 500;
  }
}

export interface FetchOptions {
  userAgent: string;
  headers?: Record<string, string>;
  etag?: string | null;
  lastModified?: string | null;
  timeoutMs?: number;
  /** Hard cap on response body size to protect the Worker's memory. */
  maxBytes?: number;
}

export interface FetchResult {
  notModified: boolean;
  status: number;
  body: string;
  etag: string | null;
  lastModified: string | null;
}

const DEFAULT_MAX_BYTES = 5 * 1024 * 1024;

function parseRetryAfter(res: Response): number | undefined {
  const ra = res.headers.get("retry-after");
  if (ra) {
    const n = Number(ra);
    if (Number.isFinite(n)) return Math.max(0, Math.round(n));
    const t = Date.parse(ra);
    if (!Number.isNaN(t)) return Math.max(0, Math.round((t - Date.now()) / 1000));
  }
  // GitHub-style rate limit reset (epoch seconds)
  const reset = res.headers.get("x-ratelimit-reset");
  if (reset && res.headers.get("x-ratelimit-remaining") === "0") {
    const n = Number(reset);
    if (Number.isFinite(n)) return Math.max(0, Math.round(n - Date.now() / 1000));
  }
  return undefined;
}

/** GET with timeout, identifying User-Agent, conditional request headers and a size cap. */
export async function httpGet(url: string, opts: FetchOptions): Promise<FetchResult> {
  const headers: Record<string, string> = { "user-agent": opts.userAgent, ...opts.headers };
  if (opts.etag) headers["if-none-match"] = opts.etag;
  if (opts.lastModified) headers["if-modified-since"] = opts.lastModified;

  let res: Response;
  try {
    res = await fetch(url, { headers, redirect: "follow", signal: AbortSignal.timeout(opts.timeoutMs ?? 15_000) });
  } catch (err) {
    throw new HttpError(`network error fetching ${url}: ${err instanceof Error ? err.message : String(err)}`, 0);
  }

  if (res.status === 304) {
    return { notModified: true, status: 304, body: "", etag: opts.etag ?? null, lastModified: opts.lastModified ?? null };
  }
  if (!res.ok) {
    await res.body?.cancel();
    throw new HttpError(`HTTP ${res.status} fetching ${url}`, res.status, parseRetryAfter(res));
  }

  const max = opts.maxBytes ?? DEFAULT_MAX_BYTES;
  const declared = Number(res.headers.get("content-length") ?? "0");
  if (declared > max) {
    await res.body?.cancel();
    throw new HttpError(`response too large (${declared} bytes) from ${url}`, 413);
  }
  const buf = await res.arrayBuffer();
  if (buf.byteLength > max) throw new HttpError(`response too large (${buf.byteLength} bytes) from ${url}`, 413);

  return {
    notModified: false,
    status: res.status,
    body: new TextDecoder().decode(buf),
    etag: res.headers.get("etag"),
    lastModified: res.headers.get("last-modified"),
  };
}
