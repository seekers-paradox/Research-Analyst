/**
 * Static assets, served by the Worker at /assets/* with long-lived caching.
 * Kept as strings so the app is a single Worker with no build step.
 */

export const CSS = /* css */ `
:root {
  --bg: #f7f7f5;
  --surface: #ffffff;
  --surface-2: #f1f1ee;
  --border: #e3e3de;
  --text: #1b1c1e;
  --muted: #62646a;
  --faint: #8d8f95;
  --accent: #3a5bd9;
  --accent-soft: #e8edfc;
  --good: #1f7a4d;
  --good-soft: #e3f3ea;
  --warn: #9a5b00;
  --warn-soft: #fbefd9;
  --hot: #b4235a;
  --hot-soft: #fbe6ee;
  --cf: #c2560c;
  --cf-soft: #fdeee2;
  --radius: 10px;
  --shadow: 0 1px 2px rgb(0 0 0 / 0.04), 0 1px 1px rgb(0 0 0 / 0.03);
  --font: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  color-scheme: light dark;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #111214;
    --surface: #18191c;
    --surface-2: #202125;
    --border: #2c2e33;
    --text: #e9e9ea;
    --muted: #a3a5ab;
    --faint: #7c7f86;
    --accent: #8aa4ff;
    --accent-soft: #1f2741;
    --good: #5fd39a;
    --good-soft: #15291f;
    --warn: #f0b45a;
    --warn-soft: #2d2412;
    --hot: #ff7aa8;
    --hot-soft: #331824;
    --cf: #ff9c55;
    --cf-soft: #33200f;
    --shadow: none;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--text); font: 15px/1.55 var(--font); }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
h1, h2, h3 { line-height: 1.25; margin: 0; letter-spacing: -0.01em; }
p { margin: 0 0 0.75em; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px; }

.skip { position: absolute; left: -999px; top: 0; }
.skip:focus { left: 8px; top: 8px; background: var(--surface); padding: 6px 10px; z-index: 10; }

/* ── Top bar & navigation ── */
.topbar { background: var(--surface); border-bottom: 1px solid var(--border); position: sticky; top: 0; z-index: 5; }
.topbar-inner { max-width: 1180px; margin: 0 auto; padding: 12px 20px 0; }
.brand { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.brand a { color: var(--text); font-weight: 700; font-size: 17px; letter-spacing: -0.02em; }
.brand a:hover { text-decoration: none; }
.brand .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: var(--accent); margin-right: 8px; box-shadow: 0 0 0 4px var(--accent-soft); }
.brand .today { color: var(--muted); font-size: 13px; }
.nav { display: flex; gap: 2px; overflow-x: auto; scrollbar-width: none; margin: 8px -6px 0; }
.nav::-webkit-scrollbar { display: none; }
.nav a { padding: 8px 10px 10px; color: var(--muted); font-size: 14px; white-space: nowrap; border-bottom: 2px solid transparent; }
.nav a:hover { color: var(--text); text-decoration: none; }
.nav a[aria-current="page"] { color: var(--text); border-bottom-color: var(--accent); font-weight: 600; }

/* ── Layout ── */
main { max-width: 1180px; margin: 0 auto; padding: 24px 20px 64px; }
.page-head { margin-bottom: 20px; }
.page-head h1 { font-size: 26px; }
.page-head .lede { color: var(--muted); margin-top: 6px; max-width: 70ch; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 28px; align-items: start; }
@media (max-width: 900px) { .grid { grid-template-columns: minmax(0, 1fr); } }
.footer { color: var(--faint); font-size: 13px; max-width: 1180px; margin: 0 auto; padding: 0 20px 32px; }

/* ── Stats ── */
.stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 24px; }
@media (max-width: 640px) { .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.stat { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px; box-shadow: var(--shadow); }
.stat .n { font-size: 22px; font-weight: 700; font-variant-numeric: tabular-nums; }
.stat .l { color: var(--muted); font-size: 12.5px; }

/* ── Notices & empty states ── */
.notice { background: var(--surface-2); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px; color: var(--muted); font-size: 14px; margin-bottom: 16px; }
.empty { background: var(--surface); border: 1px dashed var(--border); border-radius: var(--radius); padding: 32px 20px; text-align: center; color: var(--muted); }
.empty h2 { font-size: 17px; color: var(--text); margin-bottom: 6px; }

/* ── Filters ── */
.filters { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 16px; }
.chip { display: inline-block; padding: 4px 10px; border: 1px solid var(--border); border-radius: 999px; font-size: 13px; color: var(--muted); background: var(--surface); }
.chip:hover { text-decoration: none; color: var(--text); }
.chip[aria-current="true"] { background: var(--text); color: var(--bg); border-color: var(--text); }

/* ── Discovery list ── */
.list { display: flex; flex-direction: column; gap: 10px; }
.card { display: grid; grid-template-columns: 56px minmax(0, 1fr) auto; gap: 14px; background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 14px 16px; box-shadow: var(--shadow); }
@media (max-width: 560px) { .card { grid-template-columns: 44px minmax(0, 1fr); } .card .actions { grid-column: 2; } }
.card h2 { font-size: 16.5px; margin-bottom: 4px; }
.card h2 a { color: var(--text); }
.meta { color: var(--faint); font-size: 12.5px; display: flex; flex-wrap: wrap; gap: 4px 10px; margin-bottom: 6px; }
.summary { color: var(--text); margin: 0 0 4px; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.why { color: var(--muted); font-size: 14px; margin: 0; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.why b { color: var(--text); font-weight: 600; }
.tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.tag { font-size: 12px; color: var(--muted); background: var(--surface-2); border-radius: 6px; padding: 2px 7px; }
.tag:hover { color: var(--text); text-decoration: none; }

.score { width: 52px; height: 52px; border-radius: 12px; display: grid; place-items: center; font-weight: 750; font-size: 18px; font-variant-numeric: tabular-nums; background: var(--surface-2); color: var(--muted); }
.score small { display: block; font-size: 9.5px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; margin-top: -4px; opacity: 0.8; }
.score.high { background: var(--accent-soft); color: var(--accent); }
.score.mid { background: var(--good-soft); color: var(--good); }
@media (max-width: 560px) { .score { width: 42px; height: 42px; font-size: 15px; } }

.badge { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; font-weight: 600; border-radius: 6px; padding: 1px 7px; }
.badge.bt { background: var(--hot-soft); color: var(--hot); }
.badge.cf { background: var(--cf-soft); color: var(--cf); }
.badge.low { background: var(--warn-soft); color: var(--warn); }
.badge.ok { background: var(--good-soft); color: var(--good); }
.badge.inf { background: var(--surface-2); color: var(--muted); font-weight: 500; }

.actions { display: flex; align-items: flex-start; }
.save { font: inherit; font-size: 13px; background: transparent; border: 1px solid var(--border); color: var(--muted); border-radius: 8px; padding: 4px 10px; cursor: pointer; white-space: nowrap; }
.save:hover { color: var(--text); border-color: var(--muted); }
.save[aria-pressed="true"] { color: var(--accent); border-color: var(--accent); background: var(--accent-soft); }
.save[disabled] { opacity: 0.6; cursor: progress; }

.more { display: block; text-align: center; margin-top: 16px; padding: 10px; border: 1px solid var(--border); border-radius: var(--radius); background: var(--surface); color: var(--muted); }

/* ── Side panels ── */
.panel { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 14px 16px; box-shadow: var(--shadow); margin-bottom: 16px; }
.panel h3 { font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 10px; }
.panel ul { list-style: none; margin: 0; padding: 0; }
.panel li { padding: 7px 0; border-top: 1px solid var(--border); font-size: 14px; }
.panel li:first-child { border-top: 0; padding-top: 0; }
.panel .sub { color: var(--faint); font-size: 12.5px; }

/* ── Opportunities ── */
.opp { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px; box-shadow: var(--shadow); }
.opp h2 { font-size: 16.5px; margin-bottom: 6px; }
.opp dl { display: grid; grid-template-columns: 120px minmax(0, 1fr); gap: 6px 14px; margin: 10px 0 0; font-size: 14px; }
.opp dt { color: var(--muted); }
.opp dd { margin: 0; }
@media (max-width: 560px) { .opp dl { grid-template-columns: minmax(0, 1fr); } .opp dt { margin-top: 6px; } }
.opps { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 460px), 1fr)); gap: 12px; }

/* ── Detail page ── */
.crumbs { font-size: 13px; color: var(--faint); margin-bottom: 10px; }
.detail-head h1 { font-size: 28px; margin: 6px 0 10px; }
.detail-head .meta { font-size: 13px; }
@media (max-width: 560px) { .detail-head h1 { font-size: 22px; } .page-head h1 { font-size: 22px; } main { padding-top: 16px; } .section { padding: 14px 16px; } }
.section { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 18px 20px; margin-bottom: 12px; box-shadow: var(--shadow); }
.section h2 { font-size: 15px; display: flex; gap: 10px; align-items: baseline; margin-bottom: 10px; }
.section h2 .num { color: var(--faint); font-variant-numeric: tabular-nums; font-weight: 600; min-width: 1.2em; }
.section p:last-child, .section ul:last-child { margin-bottom: 0; }
.section ul { padding-left: 1.2em; margin: 0 0 0.75em; }
.section li { margin: 4px 0; }
.briefing-items { list-style: none; padding: 0; margin: 0 0 12px; }
.briefing-head { display: grid; grid-template-columns: 56px minmax(0, 1fr); gap: 14px; align-items: start; margin-bottom: 8px; }
.briefing-item h2 a { color: var(--text); }
.bod dt { font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; margin-top: 10px; }
.bod dd { margin: 2px 0 0; }
.briefing-row { grid-template-columns: 56px minmax(0, 1fr); }
.claim { margin-bottom: 10px; }
.quote { display: block; margin-top: 6px; padding: 6px 10px; border-left: 3px solid var(--good); background: var(--surface-2); color: var(--muted); font-size: 13.5px; border-radius: 0 6px 6px 0; }
.label { font-size: 12px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; margin: 12px 0 4px; }
.analysis-note { font-size: 12.5px; color: var(--faint); margin-top: 6px; }

.bars { display: flex; flex-direction: column; gap: 10px; }
.bar summary { cursor: pointer; list-style: none; }
.bar summary::-webkit-details-marker { display: none; }
.bar .row { display: grid; grid-template-columns: minmax(0, 1fr) auto; font-size: 13.5px; margin-bottom: 4px; }
.bar .row .v { font-variant-numeric: tabular-nums; font-weight: 600; }
.track { height: 6px; background: var(--surface-2); border-radius: 99px; overflow: hidden; }
.fill { height: 100%; background: var(--accent); border-radius: 99px; }
.fill.computed { background: var(--good); }
${Array.from({ length: 21 }, (_, i) => `.w${i * 5} { width: ${i * 5}%; }`).join("\n")}
.bar .why { margin-top: 6px; font-size: 13px; -webkit-line-clamp: unset; display: block; }
.method { font-size: 11px; color: var(--faint); font-weight: 500; margin-left: 4px; }
.total { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }

.sources li a { word-break: break-word; }
.note-form { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; }
.note-form textarea { font: inherit; font-size: 14px; border: 1px solid var(--border); border-radius: 8px; padding: 8px; background: var(--bg); color: var(--text); min-height: 70px; resize: vertical; }
.status { font-size: 12.5px; color: var(--faint); min-height: 1em; }

.signal-table { width: 100%; border-collapse: collapse; background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); overflow: hidden; font-size: 14px; }
.signal-table th, .signal-table td { text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--border); }
.signal-table th { color: var(--muted); font-weight: 600; font-size: 12.5px; background: var(--surface-2); }
.signal-table td.n { font-variant-numeric: tabular-nums; }
.table-wrap { overflow-x: auto; }
`;

/**
 * Progressive enhancement only: every page works without JavaScript except
 * saving bookmarks. Requests are same-origin JSON, protected by Hono's CSRF check.
 */
export const JS = /* js */ `
(function () {
  function send(slug, method, body) {
    return fetch("/api/bookmarks/" + encodeURIComponent(slug), {
      method: method,
      headers: { "content-type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
      credentials: "same-origin",
    }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r; });
  }
  document.addEventListener("click", function (e) {
    var btn = e.target.closest && e.target.closest("button.save[data-slug]");
    if (!btn) return;
    var saved = btn.getAttribute("aria-pressed") === "true";
    btn.disabled = true;
    send(btn.dataset.slug, saved ? "DELETE" : "PUT", saved ? null : {})
      .then(function () {
        btn.setAttribute("aria-pressed", saved ? "false" : "true");
        btn.textContent = saved ? "Save" : "Saved";
      })
      .catch(function () { btn.textContent = "Error — retry"; })
      .finally(function () { btn.disabled = false; });
  });
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form.matches || !form.matches("form.note-form")) return;
    e.preventDefault();
    var status = form.querySelector(".status");
    var note = form.querySelector("textarea").value.trim();
    send(form.dataset.slug, "PUT", { note: note || null })
      .then(function () {
        status.textContent = "Saved with note.";
        var b = document.querySelector('button.save[data-slug="' + form.dataset.slug + '"]');
        if (b) { b.setAttribute("aria-pressed", "true"); b.textContent = "Saved"; }
      })
      .catch(function () { status.textContent = "Could not save. Try again."; });
  });
})();
`;
