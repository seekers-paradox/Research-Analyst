// Recorded-format fixtures. Content is synthetic; structure mirrors real feeds.

export const RSS2 = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:dc="http://purl.org/dc/elements/1.1/">
<channel>
  <title>Example Engineering Blog</title>
  <link>https://blog.example.com/</link>
  <item>
    <title>Introducing Durable Tool Sandboxes &amp; faster cold starts</title>
    <link>https://blog.example.com/durable-tool-sandboxes/?utm_source=rss&amp;utm_medium=feed</link>
    <guid isPermaLink="false">post-1001</guid>
    <pubDate>Fri, 11 Dec 2026 14:00:00 GMT</pubDate>
    <dc:creator>Jane Doe</dc:creator>
    <description>Short summary.</description>
    <content:encoded><![CDATA[<p>Today we are launching <b>Durable Tool Sandboxes</b>, which let agents run tools in isolated environments.</p><script>alert(1)</script><p>Cold starts are now under 10ms.</p>]]></content:encoded>
  </item>
  <item>
    <title>Post without a date</title>
    <link>https://blog.example.com/no-date</link>
    <guid>https://blog.example.com/no-date</guid>
    <description>&lt;p&gt;Escaped HTML body&lt;/p&gt;</description>
  </item>
  <item>
    <title>Post from the future</title>
    <link>https://blog.example.com/future</link>
    <pubDate>Mon, 01 Jan 2035 00:00:00 GMT</pubDate>
  </item>
  <item>
    <description>No title and no link: must be skipped</description>
  </item>
</channel>
</rss>`;

export const ATOM = `<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Example Atom Feed</title>
  <entry>
    <title type="html">Release notes: &lt;em&gt;v2.0&lt;/em&gt;</title>
    <link rel="replies" href="https://atom.example.com/v2#comments"/>
    <link rel="alternate" href="https://atom.example.com/v2"/>
    <id>tag:atom.example.com,2026:v2</id>
    <published>2026-12-10T09:30:00Z</published>
    <updated>2026-12-12T09:30:00Z</updated>
    <author><name>Alice</name></author>
    <author><name>Bob</name></author>
    <summary>A summary</summary>
    <content type="html">&lt;p&gt;Full content of the release.&lt;/p&gt;</content>
  </entry>
  <entry>
    <title>Only updated date</title>
    <link href="https://atom.example.com/only-updated"/>
    <id>tag:atom.example.com,2026:u</id>
    <updated>2026-12-09T00:00:00Z</updated>
  </entry>
</feed>`;

export const RDF = `<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/">
  <channel rdf:about="https://rdf.example.com/"><title>RDF Feed</title></channel>
  <item rdf:about="https://rdf.example.com/a">
    <title>RDF item</title>
    <link>https://rdf.example.com/a</link>
    <dc:date>2026-12-08T10:00:00Z</dc:date>
    <description>RDF description</description>
  </item>
</rdf:RDF>`;

export const ARXIV = `<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>arXiv Query</title>
  <entry>
    <id>http://arxiv.org/abs/2612.01234v2</id>
    <updated>2026-12-11T18:00:00Z</updated>
    <published>2026-12-10T18:00:00Z</published>
    <title>Speculative Tool Execution for
      Low-Latency LLM Agents</title>
    <summary>We propose speculative tool execution, a technique that overlaps tool calls with decoding.</summary>
    <author><name>A. Researcher</name></author>
    <author><name>B. Scientist</name></author>
    <link href="http://arxiv.org/abs/2612.01234v2" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/2612.01234v2" rel="related" type="application/pdf"/>
  </entry>
</feed>`;

export const HN = JSON.stringify({
  hits: [
    { objectID: "40000001", title: "Durable Tool Sandboxes", url: "https://blog.example.com/durable-tool-sandboxes/", author: "pg", created_at: "2026-12-11T15:00:00Z", points: 420, num_comments: 180 },
    { objectID: "40000002", title: "Ask HN: What are you building?", url: null, author: "someone", created_at: "2026-12-11T16:00:00Z", points: 150, num_comments: 300, story_text: "<p>Curious &amp; interested</p>" },
    { objectID: "40000003", title: null, url: "https://x.example.com" },
  ],
});

export const GITHUB_SEARCH = JSON.stringify({
  total_count: 1,
  items: [
    {
      id: 987654,
      full_name: "acme/agent-runner",
      html_url: "https://github.com/acme/agent-runner",
      description: "Run coding agents in parallel sandboxes",
      stargazers_count: 2100,
      forks_count: 90,
      language: "TypeScript",
      topics: ["ai-agents", "mcp"],
      created_at: "2026-12-05T12:00:00Z",
      owner: { login: "acme" },
    },
  ],
});

export const GITHUB_RELEASES = JSON.stringify([
  { id: 1, html_url: "https://github.com/acme/sdk/releases/tag/v1.2.0", tag_name: "v1.2.0", name: "v1.2.0", body: "## Features\n- Streaming tools", draft: false, prerelease: false, published_at: "2026-12-11T10:00:00Z", author: { login: "bot" } },
  { id: 2, html_url: "https://github.com/acme/sdk/releases/tag/v1.3.0-rc.1", tag_name: "v1.3.0-rc.1", name: null, body: "", draft: false, prerelease: true, published_at: "2026-12-12T10:00:00Z", author: null },
  { id: 3, html_url: "https://github.com/acme/sdk/releases/tag/v9", tag_name: "v9", name: "draft", body: "", draft: true, prerelease: false, published_at: null, author: null },
]);
