export async function startJob(db: D1Database, kind: string, subject: string | null, now = new Date()): Promise<number> {
  const row = await db
    .prepare("INSERT INTO job_runs (kind, subject, started_at, status) VALUES (?, ?, ?, 'running') RETURNING id")
    .bind(kind, subject, now.toISOString())
    .first<{ id: number }>();
  return row!.id;
}

export async function finishJob(
  db: D1Database,
  id: number,
  status: "ok" | "error",
  stats: Record<string, unknown> = {},
  error?: string,
): Promise<void> {
  await db
    .prepare("UPDATE job_runs SET finished_at = ?, status = ?, stats_json = ?, error = ? WHERE id = ?")
    .bind(new Date().toISOString(), status, JSON.stringify(stats), error ?? null, id)
    .run();
}

/** Retention: job logs older than `days` are deleted. */
export async function pruneJobs(db: D1Database, days = 30, now = new Date()): Promise<void> {
  await db.prepare("DELETE FROM job_runs WHERE started_at < ?").bind(new Date(now.getTime() - days * 86400_000).toISOString()).run();
}
