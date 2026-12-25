import { useState } from "react";
import { runTool } from "../api";
import { n } from "../format";
import { Modal } from "./ui";

export type Audit = {
  source: string; title: string; title_length: number; description: string; description_length: number;
  h1: string[]; h2: string[]; h3_count: number; word_count: number; first_paragraph: string; faq_count: number;
  structured_data: string[]; images: { total: number; missing_alt: number }; links: { internal: number; external: number };
  warnings: string[]; keyword?: { phrases: string[]; in: Record<string, number>; body_count: number; density_pct: number };
  error?: string;
};
export type Speed = {
  url: string; strategy: string; performance_score: number; seo_score: number; lab: Record<string, string | null>;
  real_users: string | { overall?: string; [k: string]: unknown }; biggest_problems: string[]; error?: string;
};

const score = (v: number) => (v >= 90 ? "up" : v >= 50 ? "" : "down");

/** Audit (headings, title, words, search words) and speed (phone/desktop) for one page. */
export function PageCheck({ site, url, path, keyword, onClose }: { site: string; url: string; path: string; keyword: string; onClose: () => void }) {
  const [tab, setTab] = useState<"audit" | "speed">("audit");
  const [kw, setKw] = useState(keyword);
  const [audit, setAudit] = useState<Audit>();
  const [speed, setSpeed] = useState<Record<string, Speed>>({});
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");

  async function runAudit() {
    setBusy("audit"); setErr("");
    try { setAudit(await runTool<Audit>(site, "audit_page", { source: url, keyword: kw })); }
    catch (e) { setErr((e as Error).message); }
    finally { setBusy(""); }
  }
  async function runSpeed(strategy: "mobile" | "desktop") {
    setBusy(strategy); setErr("");
    try {
      const [r] = await runTool<Speed[]>(site, "page_speed", { paths: [path], strategy });
      if (r?.error) throw new Error(r.error);
      setSpeed((s) => ({ ...s, [strategy]: r }));
    } catch (e) { setErr((e as Error).message); }
    finally { setBusy(""); }
  }

  return (
    <Modal title={path} onClose={onClose}>
      <div role="tablist" style={{ display: "flex", gap: 8 }}>
        <button role="tab" className="pill" aria-selected={tab === "audit"} aria-pressed={tab === "audit"} onClick={() => setTab("audit")}>Audit</button>
        <button role="tab" className="pill" aria-selected={tab === "speed"} aria-pressed={tab === "speed"} onClick={() => setTab("speed")}>Speed</button>
      </div>
      {err && <p className="down small" style={{ margin: 0 }}>{err}</p>}

      {tab === "audit" ? (
        <>
          <form onSubmit={(e) => { e.preventDefault(); runAudit(); }} style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
            <label className="field" style={{ flex: 1 }}>Main search words<input value={kw} onChange={(e) => setKw(e.target.value)} placeholder="pan card scanner" /></label>
            <button className="btn primary" disabled={busy === "audit"}>{busy === "audit" ? "Checking…" : audit ? "Check again" : "Check page"}</button>
          </form>
          {audit && <AuditView audit={audit} />}
        </>
      ) : (
        <>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="btn primary" onClick={() => runSpeed("mobile")} disabled={!!busy}>{busy === "mobile" ? "Testing phone… (~30 s)" : "Test on phone"}</button>
            <button className="btn ghost" onClick={() => runSpeed("desktop")} disabled={!!busy}>{busy === "desktop" ? "Testing desktop…" : "Test on desktop"}</button>
          </div>
          {(["mobile", "desktop"] as const).filter((k) => speed[k]).map((k) => <SpeedView key={k} r={speed[k]} />)}
          {!speed.mobile && !speed.desktop && !busy && <p className="muted small" style={{ margin: 0 }}>Google PageSpeed tests the live page. Each test takes 20–40 seconds.</p>}
        </>
      )}
    </Modal>
  );
}


/** One page audit: what to fix, the numbers, and where the search words appear. */
export function AuditView({ audit }: { audit: Audit }) {
  return (
            <div style={{ display: "flex", flexDirection: "column", gap: 12, fontSize: 14 }}>
              {audit.warnings.length > 0 ? (
                <div className="tile" style={{ borderLeft: 0 }}>
                  <div className="kicker" style={{ marginBottom: 6 }}>To fix</div>
                  <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7, color: "var(--text-2)" }}>{audit.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
                </div>
              ) : <div className="tile up">✓ No problems found.</div>}
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 10 }}>
                <div className="tile"><div className="small muted">Words</div><div className="num" style={{ fontSize: 22 }}>{n(audit.word_count)}</div></div>
                <div className="tile"><div className="small muted">Sections (H2)</div><div className="num" style={{ fontSize: 22 }}>{audit.h2.length}</div></div>
                <div className="tile"><div className="small muted">FAQ questions</div><div className="num" style={{ fontSize: 22 }}>{audit.faq_count}</div></div>
              </div>
              <div><span className="small muted">Title ({audit.title_length})</span><div>{audit.title || "—"}</div></div>
              <div><span className="small muted">Description ({audit.description_length})</span><div className="muted">{audit.description || "—"}</div></div>
              <div><span className="small muted">H1</span><div>{audit.h1.join(" · ") || "—"}</div></div>
              {audit.keyword && (
                <div>
                  <span className="small muted">“{audit.keyword.phrases[0]}” found in</span>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 6 }}>
                    {Object.entries(audit.keyword.in).map(([place, c]) => (
                      <span key={place} className={`chip ${c ? "ok" : "warn"}`}>{c ? "✓" : "✗"} {place.replace("_", " ")}</span>
                    ))}
                    <span className="chip">{audit.keyword.body_count}× in text · {audit.keyword.density_pct}%</span>
                  </div>
                </div>
              )}
              <div className="small muted">Images {audit.images.total} ({audit.images.missing_alt} without alt text) · links {audit.links.internal} internal, {audit.links.external} external · {audit.structured_data.join(", ") || "no structured data"}</div>
            </div>
  );
}

/** One PageSpeed result (phone or desktop). */
export function SpeedView({ r }: { r: Speed }) {
  if (r.error) return <div className="tile down small">{r.url}: {r.error}</div>;
  return (
              <div className="tile" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", gap: 24, alignItems: "baseline", flexWrap: "wrap" }}>
                  <b>{r.strategy === "desktop" ? "Desktop" : "Phone"}</b>
                  <span>Speed <span className={`num ${score(r.performance_score)}`} style={{ fontSize: 24 }}>{r.performance_score}</span></span>
                  <span>SEO <span className={`num ${score(r.seo_score)}`} style={{ fontSize: 24 }}>{r.seo_score}</span></span>
                </div>
                <div className="small muted">{Object.entries(r.lab).map(([a, b]) => `${a} ${b ?? "—"}`).join(" · ")}</div>
                <div className="small muted">{typeof r.real_users === "string" ? r.real_users[0].toUpperCase() + r.real_users.slice(1) + "." : `Real visitors: ${String(r.real_users.overall ?? "").toLowerCase()}`}</div>
                {r.biggest_problems.length > 0 && <ul className="small" style={{ margin: 0, paddingLeft: 18, color: "var(--text-2)", lineHeight: 1.6 }}>{r.biggest_problems.map((p) => <li key={p}>{p}</li>)}</ul>}
              </div>
  );
}
