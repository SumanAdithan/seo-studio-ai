import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { get, listOf, runTool, type ChangeResult, type Run, type SiteDetail } from "../api";
import { BeforeAfter } from "../components/charts";
import { Icon } from "../components/icons";
import { Empty, Loading, Modal, Problem, useLoad } from "../components/ui";
import { n, shortDate } from "../format";
import { useApp } from "../state";
import imgChanges from "../assets/img/empty-changes.webp";

type Filter = "all" | "results" | "measuring";
const DAY = 86400000;
const keyOf = (c: { date: string; page: string; what: string }) => `${c.date}|${c.page}|${c.what}`;

export default function Changes() {
  const { site, toast, refresh } = useApp();
  const id = site!.id;
  const [params, setParams] = useSearchParams();
  const [filter, setFilter] = useState<Filter>("all");
  const [sel, setSel] = useState<string>();
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [logOpen, setLogOpen] = useState(false);
  const lessonOpen = params.get("lesson") === "1";

  const data = useLoad(async () => {
    const [detail, results] = await Promise.all([get<SiteDetail>(`/sites/${id}`), get<Run | null>(`/sites/${id}/latest/results`)]);
    const map: Record<string, ChangeResult> = {};
    for (const r of listOf<ChangeResult>(results?.result)) map[keyOf(r)] = r;
    return { detail, results: map, measured: results?.created };
  }, [id]);

  const groups = useMemo(() => {
    const out = new Map<string, SiteDetail["changes"]>();
    const changes = [...(data.data?.detail.changes ?? [])].sort((a, b) => b.date.localeCompare(a.date));
    for (const c of changes) {
      const r = data.data!.results[keyOf(c)];
      const has = !!r?.after;
      const measuring = Date.now() - new Date(c.date).getTime() < 28 * DAY;
      if (filter === "results" && !has) continue;
      if (filter === "measuring" && !measuring) continue;
      out.set(c.date, [...(out.get(c.date) ?? []), c]);
    }
    return [...out.entries()];
  }, [data.data, filter]);

  async function measure() {
    setBusy(true);
    try {
      await runTool(id, "results_of_change");
      toast("Measured every change against Google's numbers.");
      data.reload();
    } catch (e) {
      toast(`Could not measure: ${(e as Error).message}`, true);
    } finally {
      setBusy(false);
    }
  }

  if (data.loading && !data.data) return <Loading />;
  if (data.error) return <Problem error={data.error} retry={data.reload} />;
  const { detail, results, measured } = data.data!;
  const all = detail.changes;
  // the selected change, else the first one the current filter shows
  const visible = groups.flatMap(([, items]) => items);
  const selected = visible.find((c) => keyOf(c) === sel) ?? visible[0];
  const res = selected ? results[keyOf(selected)] : undefined;
  const counts = {
    results: all.filter((c) => results[keyOf(c)]?.after).length,
    measuring: all.filter((c) => Date.now() - new Date(c.date).getTime() < 28 * DAY).length,
  };

  return (
    <>
      <div className="head">
        <div>
          <h1>Changes</h1>
          <p>Every change you made, and what Google did in the 4 weeks after.</p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn ghost" onClick={measure} disabled={busy || !all.length}>{busy ? "Measuring…" : "Measure results"}</button>
          <button className="btn primary" onClick={() => setLogOpen(true)}><Icon.plus />Log a change</button>
        </div>
      </div>

      {!all.length ? (
        <Empty img={imgChanges} title="No changes logged yet" action={<button className="btn primary" onClick={() => setLogOpen(true)}>Log your first change</button>}>
          Changed a title, a heading or added a section? Log it here. Four weeks later SEO Studio shows whether Google liked it.
        </Empty>
      ) : (
        <>
          <div role="group" aria-label="Show" style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
            <button className="pill" aria-pressed={filter === "all"} onClick={() => setFilter("all")}>All {all.length}</button>
            <button className="pill" aria-pressed={filter === "results"} onClick={() => setFilter("results")}>With results {counts.results}</button>
            <button className="pill" aria-pressed={filter === "measuring"} onClick={() => setFilter("measuring")}>Measuring {counts.measuring}</button>
            {measured && <span className="small muted" style={{ marginLeft: "auto" }}>Last measured {shortDate(measured, true)}</span>}
          </div>
          <div className="row" style={{ gap: 24, alignItems: "flex-start" }}>
            <ol className="timeline" style={{ flex: "3 1 480px", minWidth: 0 }}>
              {groups.map(([date, items]) => {
                const young = Date.now() - new Date(date).getTime() < 28 * DAY;
                const shown = open[date] ? items : items.slice(0, 3);
                const ready = new Date(new Date(date).getTime() + 28 * DAY).toISOString();
                return (
                  <li key={date}>
                    <div className="tl-head">
                      <span className={`tl-dot${young ? " open" : ""}`} />
                      <h2 style={{ fontSize: 17 }}>{shortDate(date, true)}</h2>
                      <span className="small muted">{items.length} {items.length === 1 ? "change" : "changes"}{young ? ` · measuring, results from ${shortDate(ready)}` : ""}</span>
                    </div>
                    <div className="tl-body">
                      {shown.map((c) => {
                        const r = results[keyOf(c)];
                        const isSel = selected && keyOf(c) === keyOf(selected);
                        return (
                          <button key={keyOf(c)} className={`item${isSel ? " sel" : ""}`} aria-pressed={!!isSel} onClick={() => setSel(keyOf(c))}>
                            <span style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", width: "100%" }}>
                              <b style={{ fontSize: 15, wordBreak: "break-all" }}>{c.page}</b>
                              {c.keyword && <span className="chip">{c.keyword}</span>}
                              {r?.after && r.before && (
                                <span className={`small ${r.after.clicks_per_day >= r.before.clicks_per_day ? "up" : "down"}`} style={{ marginLeft: "auto" }}>
                                  {r.after.clicks_per_day >= r.before.clicks_per_day ? "▲" : "▼"} clicks/day {n(r.before.clicks_per_day, 1)} → {n(r.after.clicks_per_day, 1)}
                                </span>
                              )}
                            </span>
                            <span className="what">{c.what}</span>
                          </button>
                        );
                      })}
                      {items.length > 3 && !open[date] && (
                        <button className="link" style={{ alignSelf: "flex-start" }} onClick={() => setOpen({ ...open, [date]: true })}>Show {items.length - 3} more from this day</button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>

            {selected && (
              <aside aria-label="Selected change" style={{ flex: "2 1 340px", minWidth: 0, display: "flex", flexDirection: "column", gap: 20, position: "sticky", top: 0 }}>
                <section className="feature">
                  <div className="kicker">{shortDate(selected.date, true)}{selected.keyword ? ` · ${selected.keyword}` : ""}</div>
                  <h2 style={{ fontSize: 24, lineHeight: 1.2, wordBreak: "break-all" }}>{selected.page}</h2>
                  {res?.after && res.before ? (
                    <>
                      <div style={{ display: "flex", alignItems: "baseline", gap: 10, flexWrap: "wrap" }}>
                        <span className="big" style={{ fontSize: 48 }}>{n(res.before.clicks_per_day, 1)} → {n(res.after.clicks_per_day, 1)}</span>
                        <span>clicks a day</span>
                      </div>
                      <p>Click rate {n(res.before.ctr_pct, 1)}% → {n(res.after.ctr_pct, 1)}% · position {n(res.before.position, 1)} → {n(res.after.position, 1)}</p>
                      <p style={{ fontSize: 13 }}>4 weeks before vs {res.after_days} days after.{res.note ? ` ${res.note}.` : ""}</p>
                    </>
                  ) : (
                    <p>{res?.result ? res.result[0].toUpperCase() + res.result.slice(1) + "." : (Date.now() - new Date(selected.date).getTime() < 28 * DAY
                      ? `Measuring: full results from ${shortDate(new Date(new Date(selected.date).getTime() + 28 * DAY).toISOString())}.`
                      : "Not measured yet. Press Measure results.")}</p>
                  )}
                </section>
                <section className="card" style={{ display: "flex", flexDirection: "column", gap: 12, fontSize: 14, lineHeight: 1.5 }}>
                  <div className="kicker" style={{ color: "var(--muted)" }}>What changed</div>
                  <div className="tile" style={{ color: "var(--text-2)" }}>{selected.what}</div>
                  {res?.after && res.before && (
                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                      <span className="small muted">Clicks a day, before and after</span>
                      <BeforeAfter before={res.before.clicks_per_day} after={res.after.clicks_per_day} />
                    </div>
                  )}
                  <div style={{ display: "flex", gap: 8 }}>
                    <button className="pill" onClick={() => setParams({ lesson: "1" })}>Save a lesson</button>
                  </div>
                </section>
              </aside>
            )}
          </div>
        </>
      )}

      {logOpen && <LogChange site={id} onClose={() => setLogOpen(false)} onSaved={() => { setLogOpen(false); toast("Change logged."); data.reload(); refresh(); }} />}
      {lessonOpen && <AddLesson site={id} start={res?.after && res.before && selected ? `${selected.page}: clicks a day ${n(res.before.clicks_per_day, 1)} → ${n(res.after.clicks_per_day, 1)} after "${selected.what}"` : ""}
        onClose={() => setParams({})} onSaved={() => { setParams({}); toast("Lesson saved."); }} />}
    </>
  );
}

function LogChange({ site, onClose, onSaved }: { site: string; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ page: "/", what: "", keyword: "", day: new Date().toISOString().slice(0, 10) });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await runTool(site, "log_change", f);
      onSaved();
    } catch (x) {
      setErr((x as Error).message);
      setBusy(false);
    }
  }
  return (
    <Modal title="Log a change" onClose={onClose}>
      <form onSubmit={save} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <label className="field">Page<input required value={f.page} onChange={(e) => setF({ ...f, page: e.target.value })} placeholder="/pan-card-scan" /></label>
        <label className="field">What you changed<textarea required value={f.what} onChange={(e) => setF({ ...f, what: e.target.value })} placeholder='New title: "PAN Card Scanner – Scan & Download PDF"' /></label>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 12 }}>
          <label className="field">Main search words<input value={f.keyword} onChange={(e) => setF({ ...f, keyword: e.target.value })} placeholder="pan card scanner" /></label>
          <label className="field">Date<input type="date" value={f.day} onChange={(e) => setF({ ...f, day: e.target.value })} /></label>
        </div>
        {err && <p className="down small" style={{ margin: 0 }}>{err}</p>}
        <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy}>{busy ? "Saving…" : "Save change"}</button>
        </div>
      </form>
    </Modal>
  );
}

function AddLesson({ site, start, onClose, onSaved }: { site: string; start: string; onClose: () => void; onSaved: () => void }) {
  const [text, setText] = useState(start);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await runTool(site, "add_lesson", { lesson: text });
      onSaved();
    } catch (x) {
      setErr((x as Error).message);
      setBusy(false);
    }
  }
  return (
    <Modal title="Save a lesson" onClose={onClose}>
      <form onSubmit={save} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <label className="field">What did you learn?<textarea required value={text} onChange={(e) => setText(e.target.value)} placeholder="Putting the exact search words first in the title worked." /></label>
        {err && <p className="down small" style={{ margin: 0 }}>{err}</p>}
        <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy}>{busy ? "Saving…" : "Save lesson"}</button>
        </div>
      </form>
    </Modal>
  );
}
