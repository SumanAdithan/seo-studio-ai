import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { get, runTool, type Indexing, type Monthly, type Run, type SiteDetail } from "../api";
import { Icon } from "../components/icons";
import { PageCheck } from "../components/PageCheck";
import { Empty, Loading, Problem, useLoad } from "../components/ui";
import { n, shortDate, signed } from "../format";
import { useApp } from "../state";
import { openLink } from "./Dashboard";
import imgNone from "../assets/img/no-results.webp";
import imgReports from "../assets/img/empty-reports.webp";

type Sort = "impressions" | "clicks" | "change" | "position";
type PageRow = { path: string; keyword: string; clicks?: number; change?: number; impressions?: number; position?: number | null; indexed?: boolean | null; changed?: string };

export default function Pages() {
  const { site, toast } = useApp();
  const id = site!.id;
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const [sort, setSort] = useState<Sort>("impressions");
  const [busy, setBusy] = useState(false);
  const [check, setCheck] = useState<PageRow>();

  const data = useLoad(async () => {
    const [monthly, indexing, detail] = await Promise.all([
      get<Run | null>(`/sites/${id}/latest/monthly`),
      get<Run | null>(`/sites/${id}/latest/indexing`),
      get<SiteDetail>(`/sites/${id}`),
    ]);
    return { monthly: monthly?.result as Monthly | undefined, indexing: indexing?.result as Indexing | undefined, indexedOn: indexing?.created, detail };
  }, [id]);

  async function checkIndexing() {
    setBusy(true);
    try {
      await runTool(id, "check_indexing");
      toast("Index check done.");
      data.reload();
    } catch (e) {
      toast(`Index check failed: ${(e as Error).message}`, true);
    } finally {
      setBusy(false);
    }
  }

  if (data.loading && !data.data) return <Loading />;
  if (data.error) return <Problem error={data.error} retry={data.reload} />;
  const { monthly, indexing, indexedOn, detail } = data.data!;
  const domain = detail.profile.domain.replace(/\/$/, "");
  const clean = (u: string) => (u.startsWith(domain) ? u.slice(domain.length) || "/" : u);

  // one row per page: report numbers + index status + last logged change
  const rows = new Map<string, PageRow>();
  for (const p of monthly?.search_console?.pages ?? []) {
    // Google sometimes reports one page under two addresses (/blog and https://www…/blog): add them up
    const path = clean(p.key), had = rows.get(path);
    const row: PageRow = { path, keyword: "", clicks: p.clicks[1], change: p.clicks[1] - p.clicks[0], impressions: p.impressions[1], position: p.position[1] };
    if (had) {
      row.clicks! += had.clicks ?? 0;
      row.change! += had.change ?? 0;
      if ((had.impressions ?? 0) > (row.impressions ?? 0)) row.position = had.position;
      row.impressions! += had.impressions ?? 0;
    }
    rows.set(path, row);
  }
  for (const r of indexing?.all ?? []) {
    const row = rows.get(r.url) ?? { path: r.url, keyword: "" };
    row.indexed = r.verdict == null ? null : r.verdict === "PASS";
    rows.set(r.url, row);
  }
  for (const c of [...detail.changes].sort((a, b) => a.date.localeCompare(b.date))) {
    const row = rows.get(c.page);
    if (row) {
      row.changed = c.date;
      if (c.keyword) row.keyword = c.keyword;
    }
  }
  const missing = [...rows.values()].filter((r) => r.indexed === false);
  const key = (r: PageRow) => (sort === "position" ? -(r.position ?? 999) : (sort === "change" ? r.change : r[sort]) ?? -1e9);
  const list = [...rows.values()]
    .filter((r) => !q || `${r.path} ${r.keyword}`.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => key(b) - key(a));

  return (
    <>
      <div className="head">
        <div>
          <h1>Pages</h1>
          <p>Google numbers for {monthly ? monthly.after : "the last report"}, main search words and the last change, per page.</p>
        </div>
        <button className="btn ghost" onClick={checkIndexing} disabled={busy}>{busy ? "Checking… (1–3 min)" : "Check indexing"}</button>
      </div>

      {missing.length > 0 && (
        <div role="status" className="feature" style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 16, padding: "20px 24px", borderRadius: 20 }}>
          <Icon.warn />
          <span style={{ flex: "1 1 320px", fontSize: 15, lineHeight: 1.5 }}>
            <b>{missing.length} {missing.length === 1 ? "page is" : "pages are"} not in Google yet:</b> {missing.map((m) => m.path).join(", ")}. Ask Google to index {missing.length === 1 ? "it" : "them"} in Search Console.
          </span>
          <button className="btn dark" onClick={() => openLink("https://search.google.com/search-console")}>Open Search Console</button>
        </div>
      )}

      {!rows.size ? (
        <Empty img={imgReports} title="No page numbers yet">Run a monthly report (Reports → Run a tool) to see every page here.</Empty>
      ) : (
        <>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
            <div role="group" aria-label="Sort by" style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              {(["impressions", "clicks", "change", "position"] as Sort[]).map((s) => (
                <button key={s} className="pill" aria-pressed={sort === s} onClick={() => setSort(s)}>{s[0].toUpperCase() + s.slice(1)}</button>
              ))}
            </div>
            {q && <span className="chip">“{q}” <button className="link" aria-label="Clear search" onClick={() => setParams({})}>×</button></span>}
            <span className="small muted" style={{ marginLeft: "auto" }}>
              {list.length} pages{indexedOn ? ` · index checked ${shortDate(indexedOn)}` : " · index not checked yet"}
            </span>
          </div>
          {!list.length ? (
            <Empty img={imgNone} title="Nothing found">No page or search words match “{q}”.</Empty>
          ) : (
            <div className="tablebox">
              <table className="t" style={{ minWidth: 900 }}>
                <thead>
                  <tr>
                    <th scope="col" style={{ width: "28%" }}>Page</th><th scope="col" style={{ width: "16%" }}>Search words</th>
                    <th scope="col" className="r" style={{ width: "8%" }}>Clicks</th><th scope="col" className="r" style={{ width: "8%" }}>Change</th>
                    <th scope="col" className="r" style={{ width: "10%" }}>Impr.</th><th scope="col" className="r" style={{ width: "8%" }}>Position</th>
                    <th scope="col" style={{ width: "10%" }}>In Google</th><th scope="col" style={{ width: "8%" }}>Changed</th><th scope="col" style={{ width: "6%" }}><span className="sr">Check</span></th>
                  </tr>
                </thead>
                <tbody>
                  {list.map((r) => (
                    <tr key={r.path}>
                      <th scope="row">{r.path}</th>
                      <td className={r.keyword ? "" : "muted"}>{r.keyword || "—"}</td>
                      <td className="r">{n(r.clicks)}</td>
                      <td className={`r ${r.change ? (r.change > 0 ? "up" : "down") : "muted"}`}>{r.change == null ? "—" : `${r.change > 0 ? "▲ " : r.change < 0 ? "▼ " : ""}${signed(r.change)}`}</td>
                      <td className="r">{n(r.impressions)}</td>
                      <td className="r">{n(r.position ?? null, 1)}</td>
                      <td>{r.indexed == null ? <span className="muted small">—</span> : <span className={`chip ${r.indexed ? "ok" : "warn"}`}>{r.indexed ? "Indexed" : "Not in Google"}</span>}</td>
                      <td className="muted">{r.changed ? shortDate(r.changed) : "—"}</td>
                      <td><button className="link" onClick={() => setCheck(r)} aria-label={`Check ${r.path}`}>Check</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
      {check && <PageCheck site={id} path={check.path} url={check.path.startsWith("http") ? check.path : domain + check.path} keyword={check.keyword} onClose={() => setCheck(undefined)} />}
    </>
  );
}
