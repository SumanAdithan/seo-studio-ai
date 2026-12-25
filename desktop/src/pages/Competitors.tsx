import { useState } from "react";
import { openPath } from "@tauri-apps/plugin-opener";
import { get, inTauri, runTool, type Run, type SiteDetail } from "../api";
import { Empty, Loading, Problem, useLoad } from "../components/ui";
import { dateTime, n } from "../format";
import { useApp } from "../state";
import imgNone from "../assets/img/no-results.webp";

type PageFacts = { position?: number; source?: string; title?: string; h1?: string; words: number; h2_count: number; faq: number; kw_h1?: boolean; kw_first_p?: boolean };
type Result = {
  plan_file?: string; error?: string; errors?: string[]; people_also_ask?: string[]; related_searches?: string[];
  main?: { keyword: string; our_position_in_this_search: number | null; gaps: string[]; ours: PageFacts; competitors: PageFacts[]; error?: string };
};

export default function Competitors() {
  const { site, toast } = useApp();
  const id = site!.id;
  const [busy, setBusy] = useState("");
  const [pick, setPick] = useState<number>();
  const data = useLoad(async () => {
    const [detail, runs] = await Promise.all([get<SiteDetail>(`/sites/${id}`), get<Run[]>(`/sites/${id}/runs?kind=groundwork&limit=30`)]);
    const full = await Promise.all(runs.map((r) => get<Run>(`/runs/${r.id}`)));
    return { detail, runs: full };
  }, [id]);

  async function run(group: string) {
    setBusy(group);
    try {
      const r = await runTool<Result>(id, "groundwork", { group });
      if (r.main?.error) throw new Error(r.main.error);
      toast(`Groundwork for “${group}” ready.`);
      setPick(undefined);
      data.reload();
    } catch (e) {
      toast(`Groundwork failed: ${(e as Error).message}`, true);
    } finally {
      setBusy("");
    }
  }

  if (data.loading && !data.data) return <Loading />;
  if (data.error) return <Problem error={data.error} retry={data.reload} />;
  const { detail, runs } = data.data!;
  const groups = Object.keys(detail.profile.keyword_groups as Record<string, string[]> ?? {});
  const pages = (detail.profile.group_pages ?? {}) as Record<string, string>;
  const current = runs.find((r) => r.id === pick) ?? runs[0];
  const g = current?.result as Result | undefined;

  return (
    <>
      <div className="head">
        <div>
          <h1>Competitors</h1>
          <p>For one keyword group: who ranks on Google, how their pages compare with ours, and what to add.</p>
        </div>
      </div>

      <section className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <h2 style={{ fontSize: 17 }}>Run groundwork</h2>
        {groups.length === 0 ? (
          <p className="muted small" style={{ margin: 0 }}>Add keyword groups and their pages to the site profile (keyword_groups and group_pages in profile.json) to compare with competitors.</p>
        ) : (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {groups.map((gr) => (
              <button key={gr} className="pill" disabled={!!busy || !pages[gr]} title={pages[gr] ? `Our page: ${pages[gr]}` : "No page set for this group"} onClick={() => run(gr)}>
                {busy === gr ? `${gr}: looking up Google…` : gr}
              </button>
            ))}
          </div>
        )}
        <p className="small muted" style={{ margin: 0 }}>Google results come from your search provider (Chrome plug-in, Serper key or saved pages). A run takes 1–3 minutes.</p>
      </section>

      {!runs.length ? (
        <Empty img={imgNone} title="No groundwork yet">Pick a keyword group above to see the pages that rank and how ours compares.</Empty>
      ) : (
        <div className="row" style={{ gap: 24, alignItems: "flex-start" }}>
          <div style={{ flex: "1 1 240px", maxWidth: 300, minWidth: 0, display: "flex", flexDirection: "column", gap: 10 }}>
            {runs.map((r) => {
              const on = current?.id === r.id;
              const res = r.result as Result;
              return (
                <button key={r.id} className={`item${on ? " sel" : ""}`} aria-pressed={on} onClick={() => setPick(r.id)} style={{ gap: 4 }}>
                  <span className="kicker" style={{ color: on ? "var(--accent-text)" : "var(--muted)" }}>{String(r.params.group ?? "")} · {dateTime(r.created)}</span>
                  <b style={{ fontSize: 15 }}>{res.main?.keyword ?? res.error ?? "—"}</b>
                  <span className="small muted">{res.main ? `We are ${res.main.our_position_in_this_search ? `#${res.main.our_position_in_this_search}` : "not in the top 10"}` : ""}</span>
                </button>
              );
            })}
          </div>
          {g && (
            <article className="card glow" style={{ flex: "999 1 520px", padding: 28, display: "flex", flexDirection: "column", gap: 20 }}>
              {g.error || !g.main ? <p className="down" style={{ margin: 0 }}>{g.error ?? g.errors?.join("; ")}</p> : (
                <>
                  <div className="head" style={{ alignItems: "flex-start" }}>
                    <div>
                      <div className="small muted">Search “{g.main.keyword}”</div>
                      <h2 style={{ fontSize: 26, marginTop: 6 }}>{g.main.our_position_in_this_search ? `We are #${g.main.our_position_in_this_search}` : "We are not in the top 10"}</h2>
                    </div>
                    {g.plan_file && inTauri && <button className="pill" onClick={() => openPath(g.plan_file!)}>Open plan</button>}
                  </div>
                  <div className="feature" style={{ padding: 22, borderRadius: 20 }}>
                    <div className="kicker">What to add</div>
                    {g.main.gaps.length ? <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>{g.main.gaps.map((x) => <li key={x}>{x}</li>)}</ul> : <p>No big gaps: our page is built like the ones that rank.</p>}
                  </div>
                  <div className="tablebox" style={{ background: "#18181a" }}>
                    <table className="t" style={{ minWidth: 640 }}>
                      <thead><tr><th scope="col" style={{ width: "8%" }}>#</th><th scope="col" style={{ width: "40%" }}>Page</th><th scope="col" className="r" style={{ width: "12%" }}>Words</th><th scope="col" className="r" style={{ width: "12%" }}>Sections</th><th scope="col" className="r" style={{ width: "10%" }}>FAQ</th><th scope="col" style={{ width: "18%" }}>Words in H1</th></tr></thead>
                      <tbody>
                        <tr><td style={{ color: "var(--accent-text)", fontWeight: 600 }}>us</td><th scope="row">{(pages[String(current!.params.group)] ?? "our page")}</th><td className="r">{n(g.main.ours.words)}</td><td className="r">{g.main.ours.h2_count}</td><td className="r">{g.main.ours.faq}</td><td>{g.main.ours.kw_h1 ? <span className="chip ok">yes</span> : <span className="chip warn">no</span>}</td></tr>
                        {g.main.competitors.map((c) => (
                          <tr key={`${c.position}${c.source}`}><td>{c.position}</td><th scope="row" title={c.title}>{c.source}</th><td className="r">{n(c.words)}</td><td className="r">{c.h2_count}</td><td className="r">{c.faq}</td><td>{c.kw_h1 ? <span className="chip ok">yes</span> : <span className="chip">no</span>}</td></tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {(g.people_also_ask?.length ?? 0) > 0 && (
                    <div>
                      <h3 style={{ fontSize: 17, marginBottom: 8 }}>People also ask</h3>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>{g.people_also_ask!.map((q) => <span key={q} className="chip" style={{ fontSize: 13, padding: "6px 12px" }}>{q}</span>)}</div>
                    </div>
                  )}
                  {(g.related_searches?.length ?? 0) > 0 && (
                    <div>
                      <h3 style={{ fontSize: 17, marginBottom: 8 }}>Related searches</h3>
                      <p className="muted small" style={{ margin: 0, lineHeight: 1.7 }}>{g.related_searches!.join(" · ")}</p>
                    </div>
                  )}
                  {(g.errors?.length ?? 0) > 0 && <p className="small muted" style={{ margin: 0 }}>Notes: {g.errors!.join("; ")}</p>}
                </>
              )}
            </article>
          )}
        </div>
      )}
    </>
  );
}
