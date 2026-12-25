import { Link, useNavigate } from "react-router-dom";
import { get, type Day, type Run, type SiteSummary } from "../api";
import { Sparkline } from "../components/charts";
import { Icon } from "../components/icons";
import { Empty, Loading, Problem, useLoad } from "../components/ui";
import { byMonth, n, pct, shortDate } from "../format";
import { useApp } from "../state";
import { runSummary } from "./Reports";
import imgProjects from "../assets/img/empty-projects.webp";

const KIND: Record<string, string> = { monthly: "Monthly report", indexing: "Index check", speed: "Page speed", audit: "Page audit", groundwork: "Groundwork", research: "Research", opportunities: "Opportunities", results: "Change results" };

function SiteCard({ s, main }: { s: SiteSummary; main: boolean }) {
  const { setSite } = useApp();
  const go = useNavigate();
  const d = useLoad(() => get<Day[]>(`/sites/${s.id}/daily`), [s.id]);
  const days = d.data ?? [];
  const last = days.slice(-28).reduce((a, x) => a + x.clicks, 0), prev = days.slice(-56, -28).reduce((a, x) => a + x.clicks, 0);
  const up = last >= prev;
  return (
    <article className="card glow" style={{ flex: main ? "2 1 520px" : "1 1 420px", padding: 28, display: "flex", flexDirection: "column", gap: 22 }}>
      <div className="head" style={{ alignItems: "flex-start" }}>
        <div style={{ display: "flex", gap: 16, alignItems: "center" }}>
          <span aria-hidden="true" style={{ width: 56, height: 56, borderRadius: 16, background: "#2a2a2f", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 24, fontWeight: 700, color: "var(--accent-text)" }}>{s.name.slice(0, 1).toUpperCase()}</span>
          <div>
            <h2 style={{ fontSize: 26 }}>{s.name}</h2>
            <div className="small muted" style={{ marginTop: 4 }}>{s.domain.replace(/^https?:\/\//, "")} · {s.country}</div>
          </div>
        </div>
      </div>
      <div className="head" style={{ alignItems: "flex-end" }}>
        <div>
          <div className="small muted">Google clicks · last 28 days of data</div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 12, marginTop: 6 }}>
            <span className="big" style={{ fontSize: 52 }}>{days.length ? n(last) : "—"}</span>
            {prev > 0 && <span className={up ? "up" : "down"}>{up ? "▲" : "▼"} {pct(prev, last).replace(/^[+-]/, "")}</span>}
          </div>
        </div>
        <Sparkline values={byMonth(days, 12).map((m) => m.clicks)} />
      </div>
      <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 10 }}>
        <span className="chip" style={{ height: 34, padding: "0 14px", fontSize: 13 }}>{s.changes} changes</span>
        <span className="chip" style={{ height: 34, padding: "0 14px", fontSize: 13 }}>{n(days.length)} days of history</span>
        <span className="chip" style={{ height: 34, padding: "0 14px", fontSize: 13 }}>Last report {s.last_monthly_report ? shortDate(s.last_monthly_report) : "none yet"}</span>
        <span className="grow" />
        <button className="btn" style={{ background: "var(--text)", color: "#141415" }} onClick={() => { setSite(s.id); go("/dashboard"); }}>Open dashboard →</button>
      </div>
    </article>
  );
}

export default function Projects() {
  const { sites, site } = useApp();
  const go = useNavigate();
  const recent = useLoad(async () => (site ? Promise.all((await get<Run[]>(`/sites/${site.id}/runs?limit=4`)).map((r) => get<Run>(`/runs/${r.id}`))) : []), [site?.id]);

  return (
    <>
      <div className="head">
        <div>
          <h1>Projects</h1>
          <p>Each project is one website SEO Studio watches. Everything stays on this computer.</p>
        </div>
        <button className="btn primary" onClick={() => go("/welcome?step=site")}><Icon.plus />New project</button>
      </div>
      {!sites.length ? (
        <Empty img={imgProjects} title="No websites yet" action={<button className="btn primary" onClick={() => go("/welcome")}>Add your first website</button>}>
          Add a website and SEO Studio brings in its Google search history.
        </Empty>
      ) : (
        <div className="row">
          {sites.map((s, i) => <SiteCard key={s.id} s={s} main={i === 0} />)}
          <article className="card" style={{ flex: "1 1 280px", background: "#18181a", border: "1.5px dashed rgba(255,255,255,.14)", display: "flex", flexDirection: "column", justifyContent: "center", gap: 12 }}>
            <span aria-hidden="true" style={{ width: 48, height: 48, borderRadius: 14, background: "var(--accent-soft)", color: "var(--accent-text)", display: "flex", alignItems: "center", justifyContent: "center" }}><Icon.plus /></span>
            <h2 style={{ fontSize: 20 }}>Add a website</h2>
            <p className="muted" style={{ margin: 0, fontSize: 14, lineHeight: 1.55 }}>Pick its Search Console property. The first report brings in up to 16 months of daily clicks, so the charts start full.</p>
            <button className="btn ghost" style={{ alignSelf: "flex-start" }} onClick={() => go("/welcome?step=site")}>Add website</button>
          </article>
        </div>
      )}
      {site && (recent.data?.length ?? 0) > 0 && (
        <>
          <div className="head" style={{ alignItems: "baseline" }}>
            <h2 style={{ fontSize: 20 }}>Recent activity · {site.name}</h2>
            <Link to="/reports" className="small">All reports</Link>
          </div>
          <div className="cols">
            {recent.data!.map((r) => (
              <Link key={r.id} to="/reports" className="card sm" style={{ color: "var(--text)", display: "flex", flexDirection: "column", gap: 8 }}>
                <span className="kicker">{KIND[r.kind] ?? r.kind} · {shortDate(r.created)}</span>
                <span style={{ fontSize: 17, fontWeight: 600 }}>{r.result?.after ?? r.result?.period ?? "Open the report"}</span>
                <span className="small muted">{runSummary(r)}</span>
              </Link>
            ))}
          </div>
        </>
      )}
      {recent.error && <Problem error={recent.error} />}
      {recent.loading && !recent.data && <Loading />}
    </>
  );
}
