import { useState } from "react";
import { openPath } from "@tauri-apps/plugin-opener";
import { get, inTauri, listOf, runTool, type Indexing, type Monthly, type Run } from "../api";
import { Icon } from "../components/icons";
import { Empty, Loading, Problem, useLoad } from "../components/ui";
import { dateTime, n, shortDate } from "../format";
import { useApp } from "../state";
import imgReports from "../assets/img/empty-reports.webp";
import imgFirst from "../assets/img/first-report.webp";

const KIND: Record<string, string> = {
  monthly: "Monthly", indexing: "Index check", speed: "Page speed", audit: "Page audit", groundwork: "Groundwork",
  research: "Research", opportunities: "Opportunities", results: "Change results",
};
const TOOLS = [
  { tool: "monthly_report", label: "Monthly report", note: "Google clicks, pages and searches: last 28 days vs the 28 before (about a minute)" },
  { tool: "check_indexing", label: "Index check", note: "Asks Google whether each page in your sitemap is indexed (1–3 minutes)" },
  { tool: "find_opportunities", label: "Find opportunities", note: "Searches on page two, low click rates and new searches" },
];

export function runSummary(r: Run): string {
  const x = r.result;
  if (!x) return "";
  if (x.error) return `Failed: ${x.error}`;
  if (r.kind === "monthly" && x.search_console) {
    const c = x.search_console.totals.clicks;
    return `Clicks ${n(c[0])} → ${n(c[1])}`;
  }
  if (r.kind === "indexing") return `${x.indexed} of ${x.checked} pages indexed`;
  if (r.kind === "speed") { const l = listOf(x); return `${l.length} page${l.length === 1 ? "" : "s"} checked`; }
  if (r.kind === "results") return `${listOf(x).length} changes measured`;
  if (r.kind === "opportunities") return `${x.page_two?.length ?? 0} searches on page two`;
  return "";
}

export default function Reports() {
  const { site, toast } = useApp();
  const id = site!.id;
  const [kind, setKind] = useState("all");
  const [sel, setSel] = useState<number>();
  const [menu, setMenu] = useState(false);
  const [busy, setBusy] = useState<string>();

  const list = useLoad(async () => {
    const runs = await get<Run[]>(`/sites/${id}/runs?limit=100`);
    // the list has no results; fetch them for the short summaries (small: at most 100 runs)
    return Promise.all(runs.map((r) => get<Run>(`/runs/${r.id}`)));
  }, [id]);
  const runs = list.data ?? [];
  const current = runs.find((r) => r.id === sel) ?? runs[0];

  async function run(tool: string, label: string) {
    setMenu(false);
    setBusy(label);
    try {
      await runTool(id, tool);
      toast(`${label} ready.`);
      setSel(undefined);
      list.reload();
    } catch (e) {
      toast(`${label} failed: ${(e as Error).message}`, true);
    } finally {
      setBusy(undefined);
    }
  }

  if (list.loading && !list.data) return <Loading />;
  if (list.error) return <Problem error={list.error} retry={list.reload} />;
  const kinds = [...new Set(runs.map((r) => r.kind))];
  const shown = runs.filter((r) => kind === "all" || r.kind === kind);

  return (
    <>
      <div className="head">
        <div>
          <h1>Reports</h1>
          <p>Every tool run is saved with its full result. Markdown copies stay in the site folder.</p>
        </div>
        <div style={{ position: "relative" }}>
          <button className="btn primary" onClick={() => setMenu(!menu)} aria-expanded={menu} disabled={!!busy}>{busy ? `${busy}…` : <>Run a tool <Icon.down /></>}</button>
          {menu && (
            <div className="card" style={{ position: "absolute", right: 0, top: 50, zIndex: 5, width: 340, padding: 8, display: "flex", flexDirection: "column", gap: 4, boxShadow: "0 12px 30px rgba(0,0,0,.45)" }}>
              {TOOLS.map((t) => (
                <button key={t.tool} className="item" style={{ border: 0, padding: "12px 14px" }} onClick={() => run(t.tool, t.label)}>
                  <b>{t.label}</b>
                  <span className="what" style={{ fontSize: 13 }}>{t.note}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {!runs.length ? (
        <Empty img={imgReports} title="No reports yet" action={<button className="btn primary" onClick={() => run("monthly_report", "Monthly report")} disabled={!!busy}>{busy ? "Running…" : "Run the first monthly report"}</button>}>
          Run a tool and its result is saved here, so you can look back at any month.
        </Empty>
      ) : (
        <>
          <div role="group" aria-label="Kind" style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button className="pill" aria-pressed={kind === "all"} onClick={() => setKind("all")}>All</button>
            {kinds.map((k) => <button key={k} className="pill" aria-pressed={kind === k} onClick={() => setKind(k)}>{KIND[k] ?? k}</button>)}
          </div>
          <div className="row" style={{ gap: 24, alignItems: "flex-start" }}>
            <div style={{ flex: "1 1 280px", maxWidth: 340, minWidth: 0, display: "flex", flexDirection: "column", gap: 10 }}>
              {shown.map((r) => {
                const on = current?.id === r.id;
                return (
                  <button key={r.id} className={`item${on ? " sel" : ""}`} aria-pressed={on} onClick={() => setSel(r.id)} style={{ gap: 4 }}>
                    <span className="kicker" style={{ color: on ? "var(--accent-text)" : "var(--muted)" }}>{KIND[r.kind] ?? r.kind} · {shortDate(r.created)}</span>
                    <b style={{ fontSize: 16 }}>{r.result?.after ?? r.result?.period ?? shortDate(r.created, true)}</b>
                    <span className="small muted">{runSummary(r)}</span>
                  </button>
                );
              })}
            </div>
            {current && <Detail run={current} />}
          </div>
        </>
      )}
    </>
  );
}

function Detail({ run }: { run: Run }) {
  const file = useLoad(() => (run.file ? get<{ text: string }>(`/runs/${run.id}/file`).then((x) => x.text) : Promise.resolve("")), [run.id]);
  const x = run.result;
  return (
    <article className="card glow" style={{ flex: "999 1 480px", padding: 28, display: "flex", flexDirection: "column", gap: 24 }}>
      <div className="head" style={{ alignItems: "flex-start" }}>
        <div>
          <div className="small muted">{KIND[run.kind] ?? run.kind} · run {dateTime(run.created)}</div>
          <h2 style={{ fontSize: 26, marginTop: 6 }}>{run.kind === "monthly" && x?.after ? `${x.after} vs ${x.before}` : KIND[run.kind] ?? run.kind}</h2>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {run.file && inTauri && <button className="pill" onClick={() => openPath(run.file)}>Open Markdown</button>}
          {file.data && <button className="pill" onClick={() => navigator.clipboard.writeText(file.data!)}>Copy</button>}
        </div>
      </div>
      {x?.error ? <p className="down" style={{ margin: 0 }}>{x.error}</p>
        : run.kind === "monthly" ? <MonthlyView m={x as Monthly} />
        : run.kind === "indexing" ? <IndexView r={x as Indexing} />
        : file.data ? <div className="md">{file.data}</div>
        : <div className="md">{JSON.stringify(x, null, 2)}</div>}
    </article>
  );
}

function MonthlyView({ m }: { m: Monthly }) {
  const t = m.search_console?.totals;
  if (!t) return <p className="muted">No Search Console numbers in this report.</p>;
  const tiles: [string, number, number, boolean, number][] = [
    ["Clicks", t.clicks[0], t.clicks[1], false, 0],
    ["Impressions", t.impressions[0], t.impressions[1], false, 0],
    ["Click rate", t.ctr_pct[0], t.ctr_pct[1], false, 2],
    ["Avg position", t.position[0], t.position[1], true, 1],
  ];
  const moved = [...(m.search_console!.top_queries ?? [])]
    .sort((a, b) => Math.abs(b.clicks[1] - b.clicks[0]) + Math.abs(b.impressions[1] - b.impressions[0]) / 20 - (Math.abs(a.clicks[1] - a.clicks[0]) + Math.abs(a.impressions[1] - a.impressions[0]) / 20))
    .slice(0, 8);
  return (
    <>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 14 }}>
        {tiles.map(([label, b, a, lower, d]) => {
          const good = lower ? a < b : a > b;
          return (
            <div key={label} className="tile">
              <div className="small muted">{label}</div>
              <div className="num" style={{ marginTop: 6 }}>{n(a, d)}{label === "Click rate" ? "%" : ""}</div>
              <div className="small"><span className={a === b ? "muted" : good ? "up" : "down"}>{a === b ? "" : good ? "▲" : "▼"}</span> <span className="muted">from {n(b, d)}{label === "Click rate" ? "%" : ""}</span></div>
            </div>
          );
        })}
      </div>
      <div>
        <h3 style={{ fontSize: 17, marginBottom: 10 }}>Searches that moved</h3>
        <div className="tablebox" style={{ background: "#18181a" }}>
          <table className="t" style={{ minWidth: 520 }}>
            <thead><tr><th scope="col" style={{ width: "42%" }}>Search</th><th scope="col" className="r" style={{ width: "18%" }}>Clicks</th><th scope="col" className="r" style={{ width: "22%" }}>Impressions</th><th scope="col" className="r" style={{ width: "18%" }}>Position</th></tr></thead>
            <tbody>
              {moved.map((q) => (
                <tr key={q.key}><th scope="row">{q.key}</th><td className="r">{n(q.clicks[0])} → {n(q.clicks[1])}</td><td className="r">{n(q.impressions[0])} → {n(q.impressions[1])}</td><td className="r">{n(q.position[1], 1)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {m.bing?.note && <div className="tile" style={{ fontSize: 14, lineHeight: 1.55, color: "var(--text-2)" }}><b style={{ color: "var(--text)" }}>Bing:</b> {m.bing.totals && !m.bing.totals.after.clicks ? "no clicks yet for this site. " : ""}{m.bing.note}</div>}
    </>
  );
}

function IndexView({ r }: { r: Indexing }) {
  return (
    <>
      {r.not_indexed.length === 0 ? (
        <Empty img={imgFirst} title={`All ${r.checked} pages are in Google`} />
      ) : (
        <p style={{ margin: 0 }}><b>{r.indexed} of {r.checked}</b> pages are indexed. For the others: Search Console → URL Inspection → Request indexing.</p>
      )}
      <div className="tablebox" style={{ background: "#18181a" }}>
        <table className="t">
          <thead><tr><th scope="col" style={{ width: "50%" }}>Page</th><th scope="col" style={{ width: "20%" }}>In Google</th><th scope="col" style={{ width: "30%" }}>Google says</th></tr></thead>
          <tbody>
            {r.all.map((p) => (
              <tr key={p.url}><th scope="row">{p.url}</th><td><span className={`chip ${p.verdict === "PASS" ? "ok" : "warn"}`}>{p.verdict === "PASS" ? "Indexed" : "Not in Google"}</span></td><td className="small muted">{p.coverage ?? "—"}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
