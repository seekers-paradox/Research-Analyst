import type { BriefingContent, BriefingSource, BuildOfDay } from "./generate";

const parse = <T>(s: unknown, d: T): T => {
  try {
    return s ? (JSON.parse(String(s)) as T) : d;
  } catch {
    return d;
  }
};

/** Loads the stored analyses of the selected discoveries, in the given order. */
export async function loadBriefingSources(db: D1Database, ids: number[]): Promise<BriefingSource[]> {
  if (!ids.length) return [];
  const ph = ids.map(() => "?").join(",");
  const [rows, opps] = await db.batch([
    db
      .prepare(
        `SELECT d.id, d.slug, d.title, d.organization, d.category, d.composite_score AS score, d.what_happened, d.new_capability,
           d.why_it_matters, d.applications_json, d.learn_next_json, i.url, s.name AS source_name,
           (SELECT group_concat(t.name, '|') FROM discovery_tags dt JOIN tags t ON t.id = dt.tag_id WHERE dt.discovery_id = d.id) AS tags
         FROM discoveries d JOIN raw_items i ON i.id = d.primary_item_id JOIN sources s ON s.id = i.source_id
         WHERE d.id IN (${ph})`,
      )
      .bind(...ids),
    db.prepare(`SELECT * FROM opportunities WHERE discovery_id IN (${ph}) ORDER BY id`).bind(...ids),
  ]);
  const oppsBy = new Map<number, BriefingSource["opportunities"]>();
  for (const o of opps!.results as Record<string, any>[]) {
    const list = oppsBy.get(o.discovery_id) ?? [];
    list.push({ title: o.title, problem: o.problem, targetUser: o.target_user, solution: o.solution, technologies: parse(o.technologies_json, []), mvpScope: o.mvp_scope, difficulty: o.difficulty, limitations: o.limitations });
    oppsBy.set(o.discovery_id, list);
  }
  const byId = new Map(
    (rows!.results as Record<string, any>[]).map((r) => [
      r.id as number,
      {
        id: r.id,
        slug: r.slug,
        title: r.title,
        organization: r.organization,
        category: r.category,
        score: r.score,
        url: r.url,
        sourceName: r.source_name,
        whatHappened: r.what_happened,
        newCapability: r.new_capability,
        whyItMatters: r.why_it_matters,
        applications: parse<string[]>(r.applications_json, []),
        learnNext: parse<string[]>(r.learn_next_json, []),
        tags: r.tags ? String(r.tags).split("|") : [],
        opportunities: oppsBy.get(r.id) ?? [],
      } satisfies BriefingSource,
    ]),
  );
  return ids.map((id) => byId.get(id)).filter((x): x is BriefingSource => !!x);
}

export function formatBriefingDate(date: string): string {
  const d = new Date(`${date}T12:00:00Z`);
  return new Intl.DateTimeFormat("en-IN", { timeZone: "UTC", weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(d);
}

/** Plain Markdown version of the briefing, used for the archive export and notifications. */
export function renderBriefingMarkdown(args: {
  date: string;
  sources: BriefingSource[];
  content: BriefingContent;
  older: number[];
  baseUrl?: string;
}): string {
  const { date, sources, content, older, baseUrl } = args;
  const base = baseUrl?.replace(/\/$/, "");
  const link = (slug: string) => (base ? `${base}/d/${slug}` : `/d/${slug}`);
  const out: string[] = [`# Daily Frontier Radar — ${formatBriefingDate(date)}`, ""];
  if (!sources.length) {
    out.push("Nothing met the bar for a briefing today. No meaningful new developments were found in the last 24 hours, so nothing has been padded in.", "");
    return out.join("\n");
  }
  out.push(`${sources.length} development${sources.length === 1 ? "" : "s"} worth your attention.`, "");
  const items = new Map(content.items.map((i) => [i.id, i]));
  sources.forEach((s, n) => {
    const i = items.get(s.id)!;
    out.push(`## ${n + 1}. ${s.title}`);
    if (older.includes(s.id)) out.push("_From the day before; included because today was light._");
    out.push(
      "",
      `**What happened:** ${s.whatHappened}`,
      "",
      `**Why it matters:** ${i.whyItMatters}`,
      "",
      `**Newly possible:** ${i.newlyPossible}`,
      "",
      `**What to learn:** ${i.whatToLearn}`,
      "",
      `**What you could build:** ${i.whatToBuild}`,
      "",
      `Source: [${s.sourceName}](${s.url}) · [Full analysis](${link(s.slug)})`,
      "",
    );
  });
  out.push("---", "", "## The Build of the Day", "");
  if (content.buildOfDay) out.push(...renderBuild(content.buildOfDay, sources, link));
  else out.push("No single project stood out today.", "");
  out.push("## The Big Picture", "");
  if (content.bigPicture) {
    const refs = content.bigPicture.refs.map((id) => sources.find((s) => s.id === id)?.title).filter(Boolean);
    out.push(content.bigPicture.text, "", `_Drawn from: ${refs.join("; ")}._`, "");
  } else {
    out.push(
      sources.length < 3
        ? "Too few developments today to draw a broader conclusion."
        : content.generation === "fallback"
          ? "No broader pattern is written today (the briefing was assembled from stored analyses)."
          : "Today's developments don't share a pattern clear enough to generalise from.",
      "",
    );
  }
  return out.join("\n");
}

function renderBuild(b: BuildOfDay, sources: BriefingSource[], link: (slug: string) => string): string[] {
  const based = b.basedOn.map((id) => sources.find((s) => s.id === id)).filter((s): s is BriefingSource => !!s);
  return [
    `### ${b.title}`,
    "",
    `- **Problem:** ${b.problem}`,
    `- **For:** ${b.targetUser}`,
    `- **Solution:** ${b.solution}`,
    `- **Technologies:** ${b.technologies.join(", ") || "—"}`,
    `- **MVP scope:** ${b.mvpScope}`,
    `- **Difficulty:** ${{ S: "small (days)", M: "medium (weeks)", L: "large (months)" }[b.difficulty] ?? b.difficulty}`,
    `- **Why now:** ${b.whyToday}`,
    `- **Builds on:** ${based.map((s) => `[${s.title}](${link(s.slug)})`).join(", ")}`,
    "",
  ];
}

/** Replaces any existing briefing for the date and stores the new one. */
export async function saveBriefing(
  db: D1Database,
  args: {
    date: string;
    windowStart: string;
    windowEnd: string;
    sources: BriefingSource[];
    content: BriefingContent;
    older: number[];
    markdown: string;
    model: string | null;
    promptVersion: string | null;
  },
): Promise<number> {
  const ts = new Date().toISOString();
  const { content } = args;
  const status = args.sources.length ? "ready" : "quiet";
  await db.prepare("DELETE FROM briefings WHERE date = ?").bind(args.date).run();
  const row = await db
    .prepare(
      `INSERT INTO briefings (date, status, window_start, window_end, item_count, big_picture, big_picture_refs, build_of_day_json, markdown,
         generation, model, prompt_version, error, created_at, generated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id`,
    )
    .bind(
      args.date, status, args.windowStart, args.windowEnd, args.sources.length,
      content.bigPicture?.text ?? null, JSON.stringify(content.bigPicture?.refs ?? []),
      content.buildOfDay ? JSON.stringify(content.buildOfDay) : null, args.markdown,
      args.sources.length ? content.generation : "none", args.model, args.promptVersion, content.error ?? null, ts, ts,
    )
    .first<{ id: number }>();
  const id = row!.id;
  const items = new Map(content.items.map((i) => [i.id, i]));
  if (args.sources.length) {
    await db.batch(
      args.sources.map((s, n) => {
        const i = items.get(s.id)!;
        return db
          .prepare(
            `INSERT INTO briefing_items (briefing_id, discovery_id, position, older, why_it_matters, newly_possible, what_to_learn, what_to_build)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
          )
          .bind(id, s.id, n + 1, args.older.includes(s.id) ? 1 : 0, i.whyItMatters, i.newlyPossible, i.whatToLearn, i.whatToBuild);
      }),
    );
  }
  return id;
}

export async function recordBriefingFailure(db: D1Database, date: string, windowStart: string, windowEnd: string, error: string): Promise<void> {
  const ts = new Date().toISOString();
  await db
    .prepare(
      `INSERT INTO briefings (date, status, window_start, window_end, error, created_at) VALUES (?, 'failed', ?, ?, ?, ?)
       ON CONFLICT(date) DO UPDATE SET status = 'failed', error = excluded.error WHERE briefings.status NOT IN ('ready', 'quiet')`,
    )
    .bind(date, windowStart, windowEnd, error.slice(0, 1000), ts)
    .run();
}

// ── Reads for the API and pages ──────────────────────────────────────────────

export interface BriefingView {
  date: string;
  status: string;
  windowStart: string;
  windowEnd: string;
  generation: string | null;
  model: string | null;
  generatedAt: string | null;
  error: string | null;
  markdown: string | null;
  bigPicture: { text: string; refs: { slug: string; title: string }[] } | null;
  buildOfDay: (Omit<BuildOfDay, "basedOn"> & { basedOn: { slug: string; title: string }[] }) | null;
  items: {
    position: number;
    older: boolean;
    slug: string;
    title: string;
    organization: string | null;
    category: string;
    score: number;
    url: string;
    sourceName: string;
    whatHappened: string;
    whyItMatters: string;
    newlyPossible: string;
    whatToLearn: string;
    whatToBuild: string;
  }[];
}

export async function getBriefing(db: D1Database, date: string): Promise<BriefingView | null> {
  const b = await db.prepare("SELECT * FROM briefings WHERE date = ?").bind(date).first<Record<string, any>>();
  if (!b) return null;
  const { results } = await db
    .prepare(
      `SELECT bi.*, d.slug, d.title, d.organization, d.category, d.composite_score AS score, d.what_happened, i.url, s.name AS source_name
       FROM briefing_items bi JOIN discoveries d ON d.id = bi.discovery_id JOIN raw_items i ON i.id = d.primary_item_id JOIN sources s ON s.id = i.source_id
       WHERE bi.briefing_id = ? ORDER BY bi.position`,
    )
    .bind(b.id)
    .all<Record<string, any>>();
  const ref = async (ids: number[]) => {
    if (!ids.length) return [];
    const { results: r } = await db.prepare(`SELECT id, slug, title FROM discoveries WHERE id IN (${ids.map(() => "?").join(",")})`).bind(...ids).all<{ id: number; slug: string; title: string }>();
    return ids.map((id) => r.find((x) => x.id === id)).filter((x): x is { id: number; slug: string; title: string } => !!x).map(({ slug, title }) => ({ slug, title }));
  };
  const build = parse<BuildOfDay | null>(b.build_of_day_json, null);
  return {
    date: b.date,
    status: b.status,
    windowStart: b.window_start,
    windowEnd: b.window_end,
    generation: b.generation,
    model: b.model,
    generatedAt: b.generated_at,
    error: b.error,
    markdown: b.markdown,
    bigPicture: b.big_picture ? { text: b.big_picture, refs: await ref(parse<number[]>(b.big_picture_refs, [])) } : null,
    buildOfDay: build ? { ...build, basedOn: await ref(build.basedOn) } : null,
    items: results.map((r) => ({
      position: r.position,
      older: !!r.older,
      slug: r.slug,
      title: r.title,
      organization: r.organization,
      category: r.category,
      score: r.score,
      url: r.url,
      sourceName: r.source_name,
      whatHappened: r.what_happened,
      whyItMatters: r.why_it_matters,
      newlyPossible: r.newly_possible,
      whatToLearn: r.what_to_learn,
      whatToBuild: r.what_to_build,
    })),
  };
}

export async function listBriefings(db: D1Database, limit: number, offset: number) {
  const { results } = await db
    .prepare(
      `SELECT b.date, b.status, b.item_count AS itemCount, b.generated_at AS generatedAt, b.generation,
         (SELECT d.title FROM briefing_items bi JOIN discoveries d ON d.id = bi.discovery_id WHERE bi.briefing_id = b.id ORDER BY bi.position LIMIT 1) AS lead,
         json_extract(b.build_of_day_json, '$.title') AS buildTitle
       FROM briefings b ORDER BY b.date DESC LIMIT ? OFFSET ?`,
    )
    .bind(limit, offset)
    .all<{ date: string; status: string; itemCount: number; generatedAt: string | null; generation: string | null; lead: string | null; buildTitle: string | null }>();
  return results;
}
