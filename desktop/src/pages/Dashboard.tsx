import { useState } from "react";
import { Link } from "react-router-dom";
import { openUrl } from "@tauri-apps/plugin-opener";
import { get, inTauri, runTool, type Day, type Indexing, type Monthly, type Run, type SiteDetail } from "../api";
import { BeforeAfter, MonthlyBars, MonthlyLine } from "../components/charts";
import { Delta, Empty, Loading, Problem, useLoad } from "../components/ui";
import { byMonth, n, pct, shortDate, signed } from "../format";
import { useApp } from "../state";
import imgReports from "../assets/img/empty-reports.webp";

const CONSOLE = "https://search.google.com/search-console";
export const openLink = (url: string) => (inTauri ? openUrl(url) : window.open(url, "_blank"));

function sum(days: Day[]) {
  const c = days.reduce((a, d) => a + d.clicks, 0), i = days.reduce((a, d) => a + d.impressions, 0);
  const pos = i ? days.reduce((a, d) => a + d.position * d.impressions, 0) / i : 0;
  return { clicks: c, impressions: i, ctr: i ? (c / i) * 100 : 0, position: pos };
}

export default function Dashboard() {
  const { site, toast, refresh } = useApp();
  const [months, setMonths] = useState(12);
  const [busy, setBusy] = useState(false);
  const id = site!.id;
  const data = useLoad(async () => {
    const [daily, detail, monthly, indexing] = await Promise.all([
      get<Day[]>(`/sites/${id}/daily`),
      get<SiteDetail>(`/sites/${id}`),
      get<Run | null>(`/sites/${id}/latest/monthly`),
      get<Run | null>(`/sites/${id}/latest/indexing`),
    ]);
    return { daily, detail, monthly: monthly?.result as Monthly | undefined, monthlyRun: monthly, indexing: indexing?.result as Indexing | undefined };
  }, [id]);

  async function runReport() {
    setBusy(true);
    try {
      await runTool(id, "monthly_report");
      toast("Monthly report ready.");
      data.reload();
      refresh();
    } catch (e) {
      toast(`Report failed: ${(e as Error).message}`, true);
    } finally {
      setBusy(false);
    }
  }

  if (data.loading && !data.data) return <Loading />;
  if (data.error) return <Problem error={data.error} retry={data.reload} />;
  const { daily, detail, monthly, indexing } = data.data!;

  if (!daily.length && !monthly) {
    return (
      <Empty img={imgReports} title="No numbers yet" action={<button className="btn primary" onClick={runReport} disabled={busy}>{busy ? "Running… (about a minute)" : "Run the first monthly report"}</button>}>
        The first monthly report also brings in up to 16 months of daily Google clicks, so the charts fill straight away.
      </Empty>
    );
  }

  // last 28 days of data vs the 28 before
  const last = daily.slice(-28), prev = daily.slice(-56, -28);
  const now = sum(last), was = sum(prev);
  const period = last.length ? `${shortDate(last[0].date)} – ${shortDate(last[last.length - 1].date)}` : monthly?.after ?? "";
  const ms = byMonth(daily, months);
  const perMonth: Record<string, number> = {};
  for (const c of detail.changes) perMonth[c.date.slice(0, 7)] = (perMonth[c.date.slice(0, 7)] ?? 0) + 1;
  const yearClicks = daily.filter((d) => d.date.startsWith(daily[daily.length - 1]?.date.slice(0, 4) ?? "")).reduce((a, d) => a + d.clicks, 0);

  const moved = [...(monthly?.search_console?.pages ?? [])]
    .filter((p) => p.clicks[0] !== p.clicks[1])
    .sort((a, b) => Math.abs(b.clicks[1] - b.clicks[0]) - Math.abs(a.clicks[1] - a.clicks[0]))
    .slice(0, 4);

  const missing = indexing?.not_indexed ?? [];
  const reportAge = data.data!.monthlyRun ? (Date.now() - new Date(data.data!.monthlyRun.created).getTime()) / 86400000 : 999;

  return (
    <>
      <div className="row">
        <section className="card glow" style={{ flex: "2 1 560px", padding: "26px 28px 20px" }}>
          <div className="head" style={{ alignItems: "flex-start" }}>
            <div>
              <div className="muted small">Google clicks · last 28 days ({period})</div>
              <div style={{ display: "flex", alignItems: "baseline", gap: 12, marginTop: 6 }}>
                <span className="big">{n(now.clicks)}</span>
                {prev.length > 0 && <Delta before={was.clicks} after={now.clicks} suffix={<>{pct(was.clicks, now.clicks).replace(/^[+-]/, "")} <span className="muted" style={{ fontWeight: 400 }}>from {n(was.clicks)}</span></>} />}
              </div>
            </div>
            <div role="group" aria-label="Months shown" style={{ display: "flex", gap: 6 }}>
              {[3, 6, 12].map((m) => <button key={m} className="pill" aria-pressed={months === m} onClick={() => setMonths(m)}>{m} months</button>)}
            </div>
          </div>
          <div style={{ marginTop: 18 }}><MonthlyBars months={ms} changes={perMonth} partialDay={shortDate(daily[daily.length - 1]?.date)} /></div>
          <div className="muted small" style={{ display: "flex", flexWrap: "wrap", gap: "8px 20px", marginTop: 10 }}>
            <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span aria-hidden="true" style={{ width: 16, height: 16, borderRadius: "50%", background: "#F4F4F5", color: "#141415", fontSize: 10, fontWeight: 700, display: "inline-flex", alignItems: "center", justifyContent: "center" }}>3</span>
              changes you logged that month
            </span>
            <span>{n(yearClicks)} clicks in {daily[daily.length - 1]?.date.slice(0, 4)} · data up to {shortDate(daily[daily.length - 1]?.date)}</span>
          </div>
        </section>

        <div style={{ flex: "1 1 300px", minWidth: 0, display: "flex", flexDirection: "column", gap: 20 }}>
          <section className="feature" style={{ flex: "1 1 auto" }}>
            <div className="kicker">Next step</div>
            {missing.length > 0 ? (
              <>
                <h2 style={{ fontSize: 24, lineHeight: 1.2 }}>{missing.length} {missing.length === 1 ? "page is" : "pages are"} not in Google yet</h2>
                <p>{missing.slice(0, 3).map((m) => m.url).join(", ")}{missing.length > 3 ? "…" : ""}: ask Google to index {missing.length === 1 ? "it" : "them"} in Search Console (URL Inspection → Request indexing).</p>
                <div className="grow" />
                <button className="btn dark" style={{ alignSelf: "flex-start" }} onClick={() => openLink(CONSOLE)}>Open Search Console</button>
              </>
            ) : reportAge > 30 ? (
              <>
                <h2 style={{ fontSize: 24, lineHeight: 1.2 }}>Time for this month's report</h2>
                <p>The last monthly report is {Math.round(reportAge) < 999 ? `${Math.round(reportAge)} days old` : "missing"}. It takes about a minute.</p>
                <div className="grow" />
                <button className="btn dark" style={{ alignSelf: "flex-start" }} onClick={runReport} disabled={busy}>{busy ? "Running…" : "Run monthly report"}</button>
              </>
            ) : (
              <>
                <h2 style={{ fontSize: 24, lineHeight: 1.2 }}>Log what you change</h2>
                <p>Every title, heading or new section you log is measured 4 weeks later, so you learn what works.</p>
                <div className="grow" />
                <Link className="btn dark" style={{ alignSelf: "flex-start" }} to="/changes">Open changes</Link>
              </>
            )}
          </section>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 20 }}>
            <div className="card sm">
              <div className="muted small">Impressions</div>
              <div className="num" style={{ marginTop: 6, fontSize: 26 }}>{n(now.impressions)}</div>
              <div className="small"><Delta before={was.impressions} after={now.impressions} suffix={pct(was.impressions, now.impressions).replace(/^[+-]/, "")} /></div>
            </div>
            <div className="card sm">
              <div className="muted small">Avg position</div>
              <div className="num" style={{ marginTop: 6, fontSize: 26 }}>{n(now.position, 1)}</div>
              <div className="small"><Delta before={was.position} after={now.position} lowerIsBetter suffix={`from ${n(was.position, 1)}`} /></div>
            </div>
          </div>
        </div>
      </div>

      {moved.length > 0 && (
        <>
          <div className="head" style={{ alignItems: "baseline" }}>
            <h2 style={{ fontSize: 20 }}>Pages that moved</h2>
            <Link to="/pages" className="small">All pages</Link>
          </div>
          <div className="cols">
            {moved.map((p) => {
              const d = p.clicks[1] - p.clicks[0];
              return (
                <Link key={p.key} to={`/pages?q=${encodeURIComponent(p.key)}`} className="card sm" style={{ color: "var(--text)", display: "flex", flexDirection: "column", gap: 14, background: `linear-gradient(180deg, ${d > 0 ? "rgba(74,222,128,.10)" : "rgba(248,113,113,.10)"}, rgba(28,28,31,0) 60%), var(--card)` }}>
                  <span className="small" style={{ color: "var(--text-2)", wordBreak: "break-all" }}>{p.key}</span>
                  <span style={{ fontSize: 34, fontWeight: 700, lineHeight: 1 }}>{signed(d)} <span className="small muted" style={{ fontWeight: 500 }}>clicks {d > 0 ? "▲" : "▼"}</span></span>
                  <BeforeAfter before={p.clicks[0]} after={p.clicks[1]} />
                  <span className="small muted">{n(p.clicks[0])} → {n(p.clicks[1])} · position {n(p.position[1], 1)}</span>
                </Link>
              );
            })}
          </div>
        </>
      )}

      <div className="row">
        <section className="card" style={{ flex: "1 1 380px" }}>
          <h2 style={{ fontSize: 17 }}>Impressions by month</h2>
          <div style={{ marginTop: 12 }}><MonthlyLine months={ms} /></div>
        </section>
        <section className="card" style={{ flex: "1 1 380px", display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="head" style={{ alignItems: "center" }}>
            <h2 style={{ fontSize: 17 }}>Lessons learned</h2>
            <Link className="pill" to="/changes?lesson=1" style={{ display: "inline-flex", alignItems: "center" }}>+ Add</Link>
          </div>
          {detail.lessons.length === 0 && <p className="muted small" style={{ margin: 0 }}>When a change works, save what you learned here.</p>}
          {detail.lessons.map((l) => <div key={l} className="tile" style={{ fontSize: 14, lineHeight: 1.55, color: "#E4E4E7" }}>{l}</div>)}
        </section>
      </div>
    </>
  );
}
