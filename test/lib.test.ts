import { describe, expect, it } from "vitest";
import { validatePublishedAt } from "../src/lib/dates";
import { canonicalizeUrl } from "../src/lib/url";
import { htmlToText, titleSimilarity, truncate } from "../src/lib/text";
import { isTitleDuplicate } from "../src/pipeline/ingest";

describe("canonicalizeUrl", () => {
  it("strips tracking params, fragments, www, trailing slash and forces https", () => {
    expect(canonicalizeUrl("http://www.Example.com/a/b/?utm_source=x&b=2&a=1#frag")).toBe("https://example.com/a/b?a=1&b=2");
  });
  it("treats arXiv abs/pdf/version variants as the same paper", () => {
    const a = canonicalizeUrl("http://arxiv.org/abs/2612.01234v2");
    expect(canonicalizeUrl("https://arxiv.org/pdf/2612.01234v1.pdf")).toBe(a);
    expect(canonicalizeUrl("https://export.arxiv.org/abs/2612.01234")).toBe(a);
  });
  it("returns invalid input unchanged", () => {
    expect(canonicalizeUrl(" not a url ")).toBe("not a url");
  });
});

describe("validatePublishedAt", () => {
  const now = new Date("2026-12-14T00:00:00Z");
  it("accepts RFC 822 and ISO dates and normalises to UTC ISO", () => {
    expect(validatePublishedAt("Fri, 11 Dec 2026 14:00:00 GMT", now)).toEqual({ publishedAt: "2026-12-11T14:00:00.000Z", confidence: "source" });
    expect(validatePublishedAt("2026-12-10T18:00:00+05:30", now).publishedAt).toBe("2026-12-10T12:30:00.000Z");
  });
  it("never invents a date: missing, unparseable, future or implausible become missing", () => {
    expect(validatePublishedAt(null, now).confidence).toBe("missing");
    expect(validatePublishedAt("yesterday-ish", now)).toMatchObject({ publishedAt: null, rejected: expect.stringContaining("unparseable") });
    expect(validatePublishedAt("2035-01-01T00:00:00Z", now)).toMatchObject({ publishedAt: null, rejected: expect.stringContaining("future") });
    expect(validatePublishedAt("1970-01-01T00:00:00Z", now)).toMatchObject({ publishedAt: null, rejected: expect.stringContaining("implausible") });
  });
  it("tolerates small clock skew", () => {
    expect(validatePublishedAt("2026-12-14T00:30:00Z", now).confidence).toBe("source");
  });
});

describe("text helpers", () => {
  it("htmlToText removes scripts and tags and decodes entities", () => {
    expect(htmlToText("<p>A &amp; B</p><script>x()</script><p>C&#39;s &#x2014; d</p>")).toBe("A & B\nC's — d");
  });
  it("truncate adds an ellipsis at a word boundary", () => {
    expect(truncate("hello wonderful world", 18)).toBe("hello wonderful…");
    expect(truncate("abcdefghij klm", 8)).toBe("abcdefgh…"); // no nearby space: hard cut
    expect(truncate("short", 12)).toBe("short");
  });
  it("titleSimilarity is 1 for equivalent titles and low for unrelated ones", () => {
    expect(titleSimilarity("Hello, World!", "hello world")).toBe(1);
    expect(titleSimilarity("Durable tool sandboxes", "Quantum error correction")).toBeLessThan(0.2);
  });
});

describe("isTitleDuplicate", () => {
  it("matches near-identical headlines", () => {
    expect(isTitleDuplicate("Introducing Durable Tool Sandboxes for agents", "Introducing durable tool sandboxes for AI agents")).toBe(true);
  });
  it("does not match different versions of the same project", () => {
    expect(isTitleDuplicate("acme/agent-sdk release v1.2.3", "acme/agent-sdk release v1.2.4")).toBe(false);
  });
  it("ignores very short titles", () => {
    expect(isTitleDuplicate("v2", "v2")).toBe(false);
  });
});
