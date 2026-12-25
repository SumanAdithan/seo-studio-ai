import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { invoke } from "@tauri-apps/api/core";
import { open as pickFolder } from "@tauri-apps/plugin-dialog";
import { openPath } from "@tauri-apps/plugin-opener";
import { connect, get, inTauri, post, runTool, type Setup } from "../api";
import { useLoad } from "../components/ui";
import { useApp } from "../state";
import logo from "../assets/img/logo.png";
import imgWelcome from "../assets/img/welcome.webp";
import imgConnect from "../assets/img/setup-connect.webp";
import imgSite from "../assets/img/setup-site.webp";
import imgImport from "../assets/img/setup-import.webp";
import imgFirst from "../assets/img/first-report.webp";

const STEPS = ["welcome", "connect", "site", "import"] as const;
type Step = (typeof STEPS)[number];

function Frame({ img, step, children }: { img: string; step: Step; children: React.ReactNode }) {
  const i = STEPS.indexOf(step);
  return (
    <div className="center" style={{ background: "radial-gradient(60% 50% at 70% 30%, rgba(255,107,39,.12), rgba(20,20,21,0) 70%)" }}>
      <div style={{ width: "min(1040px, 100%)", display: "flex", flexWrap: "wrap", alignItems: "center", gap: 40 }}>
        <div style={{ flex: "1 1 380px", display: "flex", flexDirection: "column", gap: 18 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, fontWeight: 700, fontSize: 18 }}><img src={logo} alt="" width={34} height={34} />SEO Studio</div>
          {i > 0 && <div className="small muted">Step {i} of 3</div>}
          {children}
        </div>
        <img src={img} alt="" style={{ flex: "1 1 360px", minWidth: 0, maxWidth: 520, width: "100%", height: "auto" }} />
      </div>
    </div>
  );
}

export default function Welcome() {
  const [params, setParams] = useSearchParams();
  const step = (params.get("step") as Step) ?? "welcome";
  const goStep = (s: Step) => setParams({ step: s });
  if (step === "connect") return <Connect next={() => goStep("site")} />;
  if (step === "site") return <AddSite next={(id) => setParams({ step: "import", site: id })} />;
  if (step === "import") return <Import site={params.get("site") ?? ""} />;
  return <Hello next={() => goStep("connect")} />;
}

function Hello({ next }: { next: () => void }) {
  const { refresh, toast } = useApp();
  const go = useNavigate();
  async function useFolder() {
    const p = await pickFolder({ directory: true, title: "Choose your SEO Studio data folder" });
    if (typeof p !== "string") return;
    try {
      await invoke("set_data_home", { path: p });
      await connect();
      await refresh();
      const sites = await get<unknown[]>("/sites");
      toast(sites.length ? `Found ${sites.length} website${sites.length === 1 ? "" : "s"} in that folder.` : "No websites in that folder yet.");
      go(sites.length ? "/projects" : "/welcome?step=connect");
    } catch (e) {
      toast(String(e), true);
    }
  }
  return (
    <Frame img={imgWelcome} step="welcome">
      <h1 style={{ fontSize: 44, lineHeight: 1.1 }}>Your Google search numbers, on your own computer.</h1>
      <p className="muted" style={{ margin: 0, fontSize: 17, lineHeight: 1.55 }}>
        Monthly reports, every change you make and whether it worked. Nothing is uploaded: SEO Studio reads Search Console with your own sign-in and keeps everything here.
      </p>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 6 }}>
        <button className="btn primary" onClick={next}>Get started</button>
        {inTauri && <button className="btn ghost" onClick={useFolder}>I already have a data folder</button>}
      </div>
    </Frame>
  );
}

function Connect({ next }: { next: () => void }) {
  const { health, toast } = useApp();
  const setup = useLoad(() => get<Setup>("/setup"), []);
  const [busy, setBusy] = useState(false);
  const signed = setup.data?.google?.signed_in_as;
  const secrets = health ? `${health.home}${health.home.includes("\\") ? "\\" : "/"}secrets` : "";
  async function signIn() {
    setBusy(true);
    try {
      await invoke("google_login");
      setup.reload();
    } catch (e) {
      toast(`Sign-in: ${String(e)}`, true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Frame img={imgConnect} step="connect">
      <h1>Connect Google</h1>
      {signed ? (
        <>
          <p className="up" style={{ margin: 0 }}>✓ Signed in as {signed}</p>
          <p className="muted" style={{ margin: 0 }}>{setup.data?.google?.search_console_properties?.length ?? 0} Search Console properties found.</p>
          <button className="btn primary" style={{ alignSelf: "flex-start" }} onClick={next}>Continue</button>
        </>
      ) : (
        <>
          <p className="muted" style={{ margin: 0, lineHeight: 1.6 }}>
            SEO Studio signs in with your own Google Cloud “Desktop app” login file, read-only. Download it from Google Cloud (APIs &amp; Services → Credentials), save it as <b style={{ color: "var(--text)" }}>oauth-client.json</b> in the secrets folder, then press Sign in.
          </p>
          <ol className="muted small" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
            <li>Turn on the Search Console API (and the Analytics Data API for GA4).</li>
            <li>Create an OAuth client of type “Desktop app” and download its JSON.</li>
            <li>Save it as oauth-client.json in the secrets folder.</li>
          </ol>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            {inTauri && <button className="btn ghost" onClick={() => secrets && openPath(secrets)}>Open secrets folder</button>}
            <button className="btn primary" onClick={signIn} disabled={busy || !inTauri}>{busy ? "Waiting for the browser…" : "Sign in with Google"}</button>
            <button className="link" onClick={setup.reload}>{setup.loading ? "Checking…" : "Check again"}</button>
          </div>
          {setup.data?.google?.next_step && <p className="small muted" style={{ margin: 0 }}>{setup.data.google.next_step}</p>}
          <button className="link" style={{ alignSelf: "flex-start" }} onClick={next}>Skip for now</button>
        </>
      )}
    </Frame>
  );
}

const slug = (s: string) => s.toLowerCase().replace(/^https?:\/\//, "").replace(/^www\./, "").replace(/\.[a-z.]+$/, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "site";

function AddSite({ next }: { next: (id: string) => void }) {
  const { refresh, setSite } = useApp();
  const setup = useLoad(() => get<Setup>("/setup"), []);
  const props = setup.data?.google?.search_console_properties ?? [];
  const [f, setF] = useState({ name: "", domain: "", search_console_property: "", ga4_property_id: "", country: "IN", language: "en" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });

  function pickProperty(p: string) {
    const host = p.replace(/^sc-domain:/, "").replace(/^https?:\/\//, "").replace(/\/$/, "");
    setF({ ...f, search_console_property: p, domain: f.domain || `https://${p.startsWith("sc-domain:") ? `www.${host}` : host}`, name: f.name || host.split(".")[0].replace(/^\w/, (c) => c.toUpperCase()) });
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    const id = slug(f.domain || f.name);
    try {
      await post("/sites", { ...f, id, domain: f.domain.replace(/\/$/, "") });
      await refresh();
      setSite(id);
      next(id);
    } catch (x) {
      setErr((x as Error).message);
      setBusy(false);
    }
  }

  return (
    <Frame img={imgSite} step="site">
      <h1>Add your website</h1>
      <form onSubmit={save} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <label className="field">Search Console property
          {props.length ? (
            <select required value={f.search_console_property} onChange={(e) => pickProperty(e.target.value)}>
              <option value="" disabled>Choose…</option>
              {props.map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
          ) : (
            <input required value={f.search_console_property} onChange={set("search_console_property")} placeholder="sc-domain:example.com" />
          )}
          <small>As Search Console names it: sc-domain:example.com or https://example.com/</small>
        </label>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 12 }}>
          <label className="field">Name<input required value={f.name} onChange={set("name")} placeholder="My site" /></label>
          <label className="field">Domain<input required value={f.domain} onChange={set("domain")} placeholder="https://www.example.com" /></label>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 12 }}>
          <label className="field">GA4 property<input value={f.ga4_property_id} onChange={set("ga4_property_id")} placeholder="Optional" inputMode="numeric" /></label>
          <label className="field">Country<input value={f.country} onChange={set("country")} maxLength={2} /></label>
          <label className="field">Language<input value={f.language} onChange={set("language")} /></label>
        </div>
        {err && <p className="down small" style={{ margin: 0 }}>{err}</p>}
        <button className="btn primary" style={{ alignSelf: "flex-start" }} disabled={busy}>{busy ? "Saving…" : "Add website"}</button>
      </form>
    </Frame>
  );
}

function Import({ site }: { site: string }) {
  const { refresh } = useApp();
  const go = useNavigate();
  const [state, setState] = useState<"idle" | "busy" | "done" | "error">("idle");
  const [err, setErr] = useState("");
  async function start() {
    setState("busy");
    try {
      await runTool(site, "monthly_report");
      await refresh();
      setState("done");
    } catch (e) {
      setErr((e as Error).message);
      setState("error");
    }
  }
  if (state === "done") {
    return (
      <Frame img={imgFirst} step="import">
        <h1>Your first report is ready</h1>
        <p className="muted" style={{ margin: 0, fontSize: 17 }}>Up to 16 months of daily clicks are in, so every chart starts full.</p>
        <button className="btn primary" style={{ alignSelf: "flex-start" }} onClick={() => go("/dashboard")}>Open dashboard</button>
      </Frame>
    );
  }
  return (
    <Frame img={imgImport} step="import">
      <h1>Bring in your history</h1>
      <p className="muted" style={{ margin: 0, fontSize: 17, lineHeight: 1.55 }}>The first monthly report compares the last 28 days with the 28 before, and saves up to 16 months of daily Google clicks. It takes about a minute.</p>
      {state === "error" && <p className="down small" style={{ margin: 0 }}>{err}</p>}
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <button className="btn primary" onClick={start} disabled={state === "busy" || !site}>{state === "busy" ? "Working… about a minute" : state === "error" ? "Try again" : "Run the first report"}</button>
        <button className="link" onClick={() => go("/dashboard")}>Later</button>
      </div>
    </Frame>
  );
}
