import { useEffect, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { open as pickFolder } from "@tauri-apps/plugin-dialog";
import { openPath } from "@tauri-apps/plugin-opener";
import { connect, get, inTauri, post, type Profile, type Setup, type SiteDetail } from "../api";
import { Loading, useLoad } from "../components/ui";
import { useApp } from "../state";

function Conn({ letter, name, ok, okText, offText, children, action }: { letter: string; name: string; ok: boolean | null; okText: string; offText: string; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "14px 18px", padding: "18px 0", borderTop: "1px solid var(--line)" }}>
      <span aria-hidden="true" style={{ width: 44, height: 44, borderRadius: 14, background: "var(--card-2)", display: "flex", alignItems: "center", justifyContent: "center", color: "var(--accent-text)", fontWeight: 700, fontSize: 17 }}>{letter}</span>
      <div style={{ flex: "1 1 240px" }}>
        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <b style={{ fontSize: 16 }}>{name}</b>
          {ok == null ? <span className="chip">Checking…</span> : <span className={`chip ${ok ? "ok" : "warn"}`}>{ok ? okText : offText}</span>}
        </div>
        <div className="small muted" style={{ marginTop: 4, lineHeight: 1.5 }}>{children}</div>
      </div>
      {action}
    </div>
  );
}

export default function Settings() {
  const { site, health, toast, refresh, restart } = useApp();
  const setup = useLoad(() => get<Setup>("/setup"), []);
  const s = setup.data;
  const [busy, setBusy] = useState("");
  const secrets = health ? `${health.home}${health.home.includes("\\") ? "\\" : "/"}secrets` : "";

  async function signIn() {
    setBusy("google");
    try {
      await invoke<string>("google_login");
      toast("Signed in to Google.");
      setup.reload();
    } catch (e) {
      toast(`Sign-in: ${String(e)}`, true);
    } finally {
      setBusy("");
    }
  }

  async function changeFolder(path: string | null) {
    setBusy("folder");
    try {
      await invoke("set_data_home", { path });
      await connect();
      await refresh();
      setup.reload();
      toast(path ? "Using the new data folder." : "Using the default data folder.");
    } catch (e) {
      toast(String(e), true);
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <div>
        <h1>Settings</h1>
        <p className="muted" style={{ margin: "6px 0 0", fontSize: 15 }}>Connections, this site's profile and where your data lives.</p>
      </div>

      <div className="row" style={{ gap: 24, alignItems: "flex-start" }}>
        <section className="card" style={{ flex: "3 1 520px", padding: "24px 26px 8px" }}>
          <div className="head" style={{ alignItems: "center" }}>
            <h2 style={{ fontSize: 20 }}>Connections</h2>
            <button className="pill" onClick={setup.reload} disabled={setup.loading}>{setup.loading ? "Checking…" : "Check again"}</button>
          </div>
          <p className="small muted" style={{ margin: "6px 0 16px" }}>Keys and the Google sign-in are kept in the secrets folder of your data folder, never in this app or online.</p>
          <Conn letter="G" name="Google" ok={s ? !!s.google?.signed_in_as : null} okText="Signed in" offText="Not signed in"
            action={inTauri && <button className="pill" onClick={signIn} disabled={busy === "google"}>{busy === "google" ? "Waiting for the browser…" : s?.google?.signed_in_as ? "Sign in again" : "Sign in"}</button>}>
            {s?.google?.signed_in_as
              ? <>Search Console and Analytics as {s.google.signed_in_as}. Sign-in lasts about 7 days while your Google app is in Testing.</>
              : s?.google?.next_step ?? "Search Console and Analytics (read-only)."}
          </Conn>
          <Conn letter="B" name="Bing Webmaster Tools" ok={s ? !!s.bing?.key : null} okText="Key saved" offText="No key"
            action={inTauri && secrets && <button className="pill" onClick={() => openPath(secrets)}>Open secrets folder</button>}>
            {s?.bing?.key ? `Verified sites: ${s.bing.sites?.join(", ") || "none yet"}.` : "Optional. Save your Bing API key as bing-api-key.txt in the secrets folder."}
          </Conn>
          <Conn letter="P" name="PageSpeed Insights" ok={s ? s.pagespeed_key : null} okText="Key saved" offText="No key">
            {s?.pagespeed_key ? "Free key for speed checks on phone and desktop." : "Optional free key: save it as pagespeed-api-key.txt in the secrets folder."}
          </Conn>
          <Conn letter="S" name="Search results" ok={s ? true : null} okText={s?.providers.plugins.length ? "Plug-in loaded" : "Saved pages"} offText="">
            {s ? <>Sources: {s.providers.search.join(", ")}.{s.providers.plugin_errors.length ? ` Plug-in problem: ${s.providers.plugin_errors.join("; ")}` : ""}</> : "…"}
          </Conn>
        </section>

        {site ? <ProfileForm id={site.id} /> : <section className="card" style={{ flex: "2 1 340px" }}><p className="muted">Add a website to edit its profile.</p></section>}
      </div>

      <div className="cols" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
        <section className="card sm" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="kicker">Data folder</div>
          <div className="mono" style={{ color: "#e4e4e7" }}>{health?.home ?? "…"}</div>
          {inTauri && (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 4 }}>
              <button className="pill" onClick={() => health && openPath(health.home)}>Open folder</button>
              <button className="pill" disabled={busy === "folder"} onClick={async () => { const p = await pickFolder({ directory: true, title: "Choose the SEO Studio data folder" }); if (typeof p === "string") changeFolder(p); }}>Change</button>
              <button className="pill" disabled={busy === "folder"} onClick={() => changeFolder(null)}>Use default</button>
            </div>
          )}
        </section>
        <section className="card sm" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="kicker">Database</div>
          <div className="small" style={{ lineHeight: 1.5, color: "#e4e4e7" }}>seo-studio.db in the data folder: history, changes, lessons and every report. Back it up by copying the data folder.</div>
        </section>
        <section className="card sm" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div className="kicker">Engine</div>
          <div className="small" style={{ lineHeight: 1.5, color: "#e4e4e7" }}>seo-studio-ai {health?.version ?? "…"} · local API on 127.0.0.1, new secret token at every start</div>
          <button className="pill" style={{ alignSelf: "flex-start", marginTop: 4 }} onClick={restart}>Restart engine</button>
        </section>
      </div>
    </>
  );
}

const COUNTRIES = [["IN", "India"], ["US", "United States"], ["GB", "United Kingdom"], ["CA", "Canada"], ["AU", "Australia"], ["DE", "Germany"], ["FR", "France"], ["SG", "Singapore"], ["AE", "United Arab Emirates"]];

function ProfileForm({ id }: { id: string }) {
  const { toast, refresh } = useApp();
  const d = useLoad(() => get<SiteDetail>(`/sites/${id}`), [id]);
  const [p, setP] = useState<Profile>();
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (d.data) setP(d.data.profile); }, [d.data]);
  if (!p) return <section className="card" style={{ flex: "2 1 340px" }}><Loading /></section>;
  const set = (k: keyof Profile) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setP({ ...p, [k]: e.target.value });

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const { name, domain, search_console_property, ga4_property_id, country, language } = p!;
      await post(`/sites/${id}/profile`, { name, domain: domain.replace(/\/$/, ""), search_console_property, ga4_property_id, country, language });
      toast("Profile saved.");
      refresh();
    } catch (x) {
      toast((x as Error).message, true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card glow" onSubmit={save} style={{ flex: "2 1 340px", padding: "24px 26px", display: "flex", flexDirection: "column", gap: 16 }}>
      <h2 style={{ fontSize: 20 }}>Site profile</h2>
      <label className="field">Name<input required value={p.name} onChange={set("name")} /></label>
      <label className="field">Domain<input required value={p.domain} onChange={set("domain")} placeholder="https://example.com" /></label>
      <label className="field">Search Console property<input required value={p.search_console_property} onChange={set("search_console_property")} placeholder="sc-domain:example.com" /></label>
      <label className="field">Analytics (GA4) property<input value={p.ga4_property_id} onChange={set("ga4_property_id")} placeholder="Numbers only" inputMode="numeric" /></label>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 12 }}>
        <label className="field">Country
          <select value={p.country} onChange={set("country")}>
            {!COUNTRIES.some(([c]) => c === p.country) && <option value={p.country}>{p.country}</option>}
            {COUNTRIES.map(([c, name]) => <option key={c} value={c}>{name}</option>)}
          </select>
        </label>
        <label className="field">Language<input value={p.language} onChange={set("language")} placeholder="en" /></label>
      </div>
      <button className="btn primary" style={{ alignSelf: "flex-start" }} disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>
    </form>
  );
}
