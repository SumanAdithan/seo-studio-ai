import { useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import logo from "../assets/img/logo.png";
import { useApp } from "../state";
import { Icon } from "./icons";
import { Toast } from "./ui";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: Icon.dashboard },
  { to: "/changes", label: "Changes", icon: Icon.changes },
  { to: "/reports", label: "Reports", icon: Icon.reports },
  { to: "/pages", label: "Pages", icon: Icon.pages },
];
const GROW = [
  { to: "/opportunities", label: "Opportunities", icon: Icon.opportunities },
  { to: "/competitors", label: "Competitors", icon: Icon.competitors },
  { to: "/research", label: "Research", icon: Icon.research },
];

function Item({ to, label, icon: I, disabled }: { to: string; label: string; icon: () => ReactNode; disabled?: boolean }) {
  return (
    <NavLink to={to} className={({ isActive }) => `nl${isActive ? " active" : ""}`} aria-disabled={disabled || undefined}>
      <span className="ic"><I /></span>
      <span className="label">{label}</span>
    </NavLink>
  );
}

export function Layout({ children }: { children: ReactNode }) {
  const { site, sites, setSite, health, note, clearNote } = useApp();
  const [q, setQ] = useState("");
  const go = useNavigate();
  return (
    <div className="app">
      <nav className="side" aria-label="Main">
        <div className="brand"><img src={logo} alt="" /><span>SEO Studio</span></div>
        <Item to="/projects" label="Projects" icon={Icon.projects} />
        {site && <div className="side-label" title={site.name}>{site.name}</div>}
        {NAV.map((n) => <Item key={n.to} {...n} disabled={!site} />)}
        {site && <div className="side-label">Grow</div>}
        {GROW.map((n) => <Item key={n.to} {...n} disabled={!site} />)}
        <div style={{ flex: "1 1 40px" }} />
        <Item to="/settings" label="Settings" icon={Icon.settings} />
        <div className="engine-card">
          <b><span className="dot" />Engine running</b>
          <span>Version {health?.version ?? "…"}, on this computer</span>
        </div>
      </nav>
      <main className="main">
        <div className="page">
          <div className="topbar">
            <form className="search" role="search" onSubmit={(e) => { e.preventDefault(); go(`/pages?q=${encodeURIComponent(q)}`); }}>
              <Icon.search />
              <label className="sr" htmlFor="q">Search pages and keywords</label>
              <input id="q" type="search" placeholder="Search pages and keywords" value={q} onChange={(e) => setQ(e.target.value)} />
            </form>
            <div className="grow" />
            {sites.length > 0 && site && (
              <label style={{ display: "flex", alignItems: "center", gap: 10, height: 44, padding: "0 12px 0 6px", borderRadius: 12, border: "1px solid var(--line-2)", background: "var(--card)" }}>
                <span aria-hidden="true" style={{ width: 32, height: 32, borderRadius: 9, background: "#2a2a2f", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 700, color: "var(--accent-text)" }}>
                  {site.name.slice(0, 1).toUpperCase()}
                </span>
                <span className="sr">Website</span>
                <select value={site.id} onChange={(e) => setSite(e.target.value)} style={{ border: 0, background: "transparent", fontWeight: 500, fontSize: 14, cursor: "pointer", outline: 0 }}>
                  {sites.map((s) => <option key={s.id} value={s.id} style={{ background: "#1c1c1f" }}>{s.domain.replace(/^https?:\/\//, "")}</option>)}
                </select>
              </label>
            )}
          </div>
          {children}
        </div>
      </main>
      {note && <Toast text={note.text} error={note.error} onDone={clearNote} />}
    </div>
  );
}
