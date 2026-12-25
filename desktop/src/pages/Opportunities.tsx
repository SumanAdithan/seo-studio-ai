import { useState } from "react";
import { get, runTool, type Pair, type Run } from "../api";
import { Empty, Loading, Problem, useLoad } from "../components/ui";
import { dateTime, n, shortDate } from "../format";
import { useApp } from "../state";
import imgNone from "../assets/img/no-results.webp";

type Item = { key: string; page?: string; reason: string; clicks: Pair; impressions: Pair; ctr_pct: Pair; position: [number | null, number | null]; recently_changed?: string };
export type OppResult = { period: string; page_two: Item[]; low_click_rate: Item[]; new_searches: Item[]; dropped_pages: Item[]; note: string; error?: string };

const SECTIONS: { key: keyof OppResult; title: string; tip: string }[] = [
  { key: "page_two", title: "Searches on page two", tip: "Google shows you at position 8–20. A better title, heading or section can lift these to page one." },
  { key: "low_click_rate", title: "Low click rate", tip: "You're on page one but few people click. Rewrite the title and description so they match the search." },
  { key: "new_searches", title: "New searches", tip: "Searches that started showing you this period. Check the page answers them." },
  { key: "dropped_pages", title: "Pages that dropped", tip: "Clicks halved or position fell 3 or more. Check what changed." },
];

export default function Opportunities() {
  const { site, toast } = useApp();
  const id = site!.id;
  const [busy, setBusy] = useState(false);
  const data = useLoad(() => get<Run | null>(`/sites/${id}/latest/opportunities`), [id]);

  async function find() {
    setBusy(true);
    try {
      await runTool(id, "find_opportunities");
      toast("Opportunities updated.");
      data.reload();
    } catch (e) {
      toast(`Could not find opportunities: ${(e as Error).message}`, true);
    } finally {
      setBusy(false);
    }
  }

  if (data.loading && data.data === undefined) return <Loading />;
  if (data.error) return <Problem error={data.error} retry={data.reload} />;
  const r = data.data?.result as OppResult | undefined;

  return (
    <>
      <div className="head">
        <div>
          <h1>Opportunities</h1>
          <p>Searches where a small change can bring more clicks{r?.period ? ` · ${r.period}` : ""}{data.data ? ` · found ${dateTime(data.data.created)}` : ""}.</p>
        </div>
        <button className="btn primary" onClick={find} disabled={busy}>{busy ? "Looking… (about a minute)" : r ? "Find again" : "Find opportunities"}</button>
      </div>
      {!r ? (
        <Empty img={imgNone} title="Nothing looked at yet" action={<button className="btn primary" onClick={find} disabled={busy}>{busy ? "Looking…" : "Find opportunities"}</button>}>
          SEO Studio reads the last 28 days of Search Console and lists the searches closest to more clicks.
        </Empty>
      ) : r.error ? (
        <Problem error={new Error(r.error)} retry={find} />
      ) : (
        <OpportunityTables r={r} />
      )}
    </>
  );
}

/** The four lists of a find_opportunities run (also shown on the Reports screen). */
export function OpportunityTables({ r }: { r: OppResult }) {
  return (
        <>
          <p className="small muted" style={{ margin: 0 }}>Pages tagged “changed” were edited in the last 4 weeks: wait for their results before changing them again. Hover the tag to see what changed.</p>
          {SECTIONS.map(({ key, title, tip }) => {
            const items = (r[key] as Item[]) ?? [];
            return (
              <section key={key} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div className="head" style={{ alignItems: "baseline" }}>
                  <h2 style={{ fontSize: 20 }}>{title} <span className="muted" style={{ fontWeight: 400, fontSize: 15 }}>{items.length}</span></h2>
                </div>
                <p className="small muted" style={{ margin: 0 }}>{tip}</p>
                {items.length === 0 ? <div className="tile small muted">None right now.</div> : (
                  <div className="tablebox">
                    <table className="t" style={{ minWidth: 820 }}>
                      <thead>
                        <tr>
                          <th scope="col" style={{ width: "30%" }}>{key === "dropped_pages" ? "Page" : "Search"}</th>
                          {key !== "dropped_pages" && <th scope="col" style={{ width: "22%" }}>Page</th>}
                          <th scope="col" className="r" style={{ width: "12%" }}>Impressions</th>
                          <th scope="col" className="r" style={{ width: "10%" }}>Clicks</th>
                          <th scope="col" className="r" style={{ width: "10%" }}>Position</th>
                          <th scope="col" style={{ width: key === "dropped_pages" ? "38%" : "16%" }}>Why</th>
                        </tr>
                      </thead>
                      <tbody>
                        {items.map((it) => (
                          <tr key={`${it.key}|${it.page ?? ""}`}>
                            <th scope="row">{it.key}</th>
                            {key !== "dropped_pages" && <td className="muted" style={{ wordBreak: "break-all" }}><span>{it.page}</span>{it.recently_changed && (
                              <span className="chip warn" style={{ marginLeft: 8 }} title={it.recently_changed}>changed {shortDate(it.recently_changed.slice(0, 10))}</span>
                            )}</td>}
                            <td className="r">{n(it.impressions[0])} → {n(it.impressions[1])}</td>
                            <td className="r">{n(it.clicks[0])} → {n(it.clicks[1])}</td>
                            <td className="r">{n(it.position[1], 1)}</td>
                            <td className="small muted">{it.reason.replace(/^position [\d.]+: /, "").replace(/^page 2, /, "")}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            );
          })}
        </>
  );
}
