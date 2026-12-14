const TRACKING_PARAMS = /^(utm_[a-z]+|ref|ref_src|ref_url|source|fbclid|gclid|mc_cid|mc_eid|_hsenc|_hsmi|mkt_tok)$/i;

/**
 * Canonical form used for duplicate detection. Two URLs that point at the same
 * document should canonicalise to the same string.
 */
export function canonicalizeUrl(raw: string): string {
  let u: URL;
  try {
    u = new URL(raw.trim());
  } catch {
    return raw.trim();
  }
  u.protocol = "https:";
  u.hostname = u.hostname.toLowerCase().replace(/^www\./, "");
  u.hash = "";
  if ((u.port === "443" || u.port === "80")) u.port = "";
  const kept = [...u.searchParams.entries()].filter(([k]) => !TRACKING_PARAMS.test(k));
  kept.sort(([a], [b]) => a.localeCompare(b));
  u.search = kept.length ? "?" + new URLSearchParams(kept).toString() : "";
  // arXiv: abs/pdf and version suffixes refer to the same paper.
  if (u.hostname === "arxiv.org" || u.hostname === "export.arxiv.org") {
    u.hostname = "arxiv.org";
    u.pathname = u.pathname.replace(/^\/pdf\//, "/abs/").replace(/\.pdf$/, "").replace(/v\d+$/, "");
  }
  let path = u.pathname.replace(/\/{2,}/g, "/");
  if (path.length > 1 && path.endsWith("/")) path = path.slice(0, -1);
  u.pathname = path;
  return u.toString();
}

export function isHttpUrl(raw: string): boolean {
  try {
    const u = new URL(raw);
    return u.protocol === "https:" || u.protocol === "http:";
  } catch {
    return false;
  }
}
