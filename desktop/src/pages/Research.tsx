import { useState } from "react";
import { openPath } from "@tauri-apps/plugin-opener";
import { get, inTauri, runTool, type Run } from "../api";
import { Empty, Loading, Problem, useLoad } from "../components/ui";
import { dateTime, n } from "../format";
import { useApp } from "../state";
import imgNone from "../assets/img/no-results.webp";

type Rank = { tool: string; score: number; demand_score: number; bing_per_month: number; trends_interest: number | null; trend_direction: string; competition: string; big_sites?: string[]; our_impressions?: number };
type Result = { report_file?: string; errors?: string[]; ranking?: Rank[]; error?: string };

const EXAMPLE = "QR code generator: qr code generator, upi qr code\nPassport photo: passport size photo, passport photo maker";

/** "Idea: kw1, kw2" lines → {"Idea": ["kw1", "kw2"]} */
function parse(text: string) {
  const out: Record<string, string[]> = {};
  for (const line of text.split("\n")) {
    const [name, rest] = line.split(":");
    const kws = (rest ?? name).split(",").map((k) => k.trim().toLowerCase()).filter(Boolean);
    if (name.trim() && kws.length) out[name.trim()] = kws;
  }
  return out;
}

export default function Research() {
  const { site, toast } = useApp();
  const id = site!.id;
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [pick, setPick] = useState<number>();
  const data = useLoad(async () => {
    const runs = await get<Run[]>(`/sites/${id}/runs?kind=research&limit=20`);
    return Promise.all(runs.map((r) => get<Run>(`/runs/${r.id}`)));
  }, [id]);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    const candidates = parse(text);
    if (!Object.keys(candidates).length) return toast("Write one idea per line: Name: keyword, keyword", true);
    setBusy(true);
    try {
      await runTool(id, "market_research", { candidates });
      toast("Research ready.");
      setPick(undefined);
      data.reload();
    } catch (x) {
      toast(`Research failed: ${(x as Error).message}`, true);
    } finally {
      setBusy(false);
    }
  }

  if (data.loading && !data.data) return <Loading />;
  if (data.error) return <Problem error={data.error} retry={data.reload} />;
  const runs = data.data!;
  const current = runs.find((r) => r.id === pick) ?? runs[0];
  const r = current?.result as Result | undefined;

  return (
    <>
      <div className="head">
        <div>
          <h1>Research</h1>
          <p>Compare ideas for new pages or tools: searches per month, Google Trends, page-one competition and where Google already shows you.</p>
        </div>
      </div>

      <form className="card" onSubmit={run} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <label className="field">Ideas, one per line: name, then its search words
          <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder={EXAMPLE} style={{ height: 110 }} />
          <small>Uses Bing searches, Google Trends (or a Trends CSV you saved) and Google results from your search provider. Takes a few minutes.</small>
        </label>
        <button className="btn primary" style={{ alignSelf: "flex-start" }} disabled={busy}>{busy ? "Researching… (a few minutes)" : "Rank these ideas"}</button>
      </form>

      {!runs.length ? (
        <Empty img={imgNone} title="No research yet">Write two or more ideas above and SEO Studio ranks them by demand and competition.</Empty>
      ) : (
        <div className="row" style={{ gap: 24, alignItems: "flex-start" }}>
          <div style={{ flex: "1 1 220px", maxWidth: 280, minWidth: 0, display: "flex", flexDirection: "column", gap: 10 }}>
            {runs.map((x) => {
              const on = current?.id === x.id;
              const res = x.result as Result;
              return (
                <button key={x.id} className={`item${on ? " sel" : ""}`} aria-pressed={on} onClick={() => setPick(x.id)} style={{ gap: 4 }}>
                  <span className="kicker" style={{ color: on ? "var(--accent-text)" : "var(--muted)" }}>{dateTime(x.created)}</span>
                  <b style={{ fontSize: 15 }}>{res.ranking?.map((t) => t.tool).join(", ") ?? res.error}</b>
                </button>
              );
            })}
          </div>
          {r && (
            <article className="card glow" style={{ flex: "999 1 520px", padding: 28, display: "flex", flexDirection: "column", gap: 18 }}>
              {r.error ? <p className="down" style={{ margin: 0 }}>{r.error}</p> : (
                <>
                  <div className="head" style={{ alignItems: "flex-start" }}>
                    <h2 style={{ fontSize: 24 }}>{r.ranking?.[0] ? `Best bet: ${r.ranking[0].tool}` : "Ranking"}</h2>
                    {r.report_file && inTauri && <button className="pill" onClick={() => openPath(r.report_file!)}>Open report</button>}
                  </div>
                  <div className="tablebox" style={{ background: "#18181a" }}>
                    <table className="t" style={{ minWidth: 720 }}>
                      <thead><tr><th scope="col" style={{ width: "6%" }}>#</th><th scope="col" style={{ width: "26%" }}>Idea</th><th scope="col" className="r" style={{ width: "10%" }}>Score</th><th scope="col" className="r" style={{ width: "14%" }}>Bing / month</th><th scope="col" className="r" style={{ width: "12%" }}>Trends</th><th scope="col" style={{ width: "16%" }}>Competition</th><th scope="col" className="r" style={{ width: "16%" }}>We already show</th></tr></thead>
                      <tbody>
                        {r.ranking?.map((t, i) => (
                          <tr key={t.tool}>
                            <td>{i + 1}</td><th scope="row">{t.tool}</th><td className="r" style={{ fontWeight: 700 }}>{t.score}</td>
                            <td className="r">{n(t.bing_per_month)}</td><td className="r">{t.trends_interest ?? "—"} {t.trend_direction === "up" ? "▲" : t.trend_direction === "down" ? "▼" : ""}</td>
                            <td><span className={`chip ${/low/i.test(t.competition) ? "ok" : /high/i.test(t.competition) ? "bad" : ""}`}>{t.competition}</span></td>
                            <td className="r">{t.our_impressions ? `${n(t.our_impressions)} impressions` : "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {(r.errors?.length ?? 0) > 0 && <p className="small muted" style={{ margin: 0 }}>Notes: {r.errors!.join("; ")}</p>}
                </>
              )}
            </article>
          )}
        </div>
      )}
    </>
  );
}
