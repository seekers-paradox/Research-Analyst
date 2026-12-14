import { httpGet } from "../lib/http";
import { htmlToText, truncate } from "../lib/text";

export const ARTICLE_MAX_CHARS = 16_000;

/** Minimal robots.txt check for our user agent / "*" (Disallow prefixes only). */
export function robotsAllows(robotsTxt: string, userAgent: string, path: string): boolean {
  const ua = userAgent.toLowerCase().split("/")[0]!;
  const groups: { agents: string[]; disallow: string[]; allow: string[] }[] = [];
  let current: (typeof groups)[number] | null = null;
  let lastWasAgent = false;
  for (const rawLine of robotsTxt.split(/\r?\n/)) {
    const line = rawLine.replace(/#.*/, "").trim();
    const m = line.match(/^([a-z-]+)\s*:\s*(.*)$/i);
    if (!m) continue;
    const key = m[1]!.toLowerCase();
    const value = m[2]!.trim();
    if (key === "user-agent") {
      if (!current || !lastWasAgent) groups.push((current = { agents: [], disallow: [], allow: [] }));
      current.agents.push(value.toLowerCase());
      lastWasAgent = true;
    } else {
      lastWasAgent = false;
      if (!current) continue;
      if (key === "disallow" && value) current.disallow.push(value);
      if (key === "allow" && value) current.allow.push(value);
    }
  }
  const group = groups.find((g) => g.agents.some((a) => a !== "*" && ua.includes(a))) ?? groups.find((g) => g.agents.includes("*"));
  if (!group) return true;
  const longest = (rules: string[]) => Math.max(-1, ...rules.filter((r) => path.startsWith(r.replace(/\*$/, ""))).map((r) => r.length));
  return longest(group.allow) >= longest(group.disallow);
}

/** Extracts the main readable text of an HTML page. */
export function extractArticleText(html: string): string {
  const pick = html.match(/<article[\s\S]*?<\/article>/i)?.[0] ?? html.match(/<main[\s\S]*?<\/main>/i)?.[0] ?? html.match(/<body[\s\S]*?<\/body>/i)?.[0] ?? html;
  const cleaned = pick.replace(/<(nav|header|footer|aside|form)[\s\S]*?<\/\1>/gi, " ");
  return truncate(htmlToText(cleaned), ARTICLE_MAX_CHARS);
}

/**
 * Fetches the article behind a short feed entry, respecting robots.txt.
 * Returns null when not allowed or on any failure (analysis then proceeds on
 * the excerpt with lower confidence).
 */
export async function fetchArticleText(url: string, userAgent: string): Promise<string | null> {
  let u: URL;
  try {
    u = new URL(url);
  } catch {
    return null;
  }
  if (u.hostname === "news.ycombinator.com" || u.hostname === "github.com") return null; // covered by APIs
  try {
    const robots = await httpGet(`${u.origin}/robots.txt`, { userAgent, timeoutMs: 8000, maxBytes: 512 * 1024 }).catch(() => null);
    if (robots && !robotsAllows(robots.body, userAgent, u.pathname)) return null;
    const page = await httpGet(u.toString(), { userAgent, timeoutMs: 15_000, maxBytes: 3 * 1024 * 1024, headers: { accept: "text/html" } });
    const text = extractArticleText(page.body);
    return text.length >= 200 ? text : null;
  } catch {
    return null;
  }
}
