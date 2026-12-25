// Talks to the local engine (`seo-studio api`) on 127.0.0.1 with its secret token.
// In the app, Tauri starts the engine and tells us the port; in a plain browser (for testing) pass
// ?port=8765&token=... once and it is remembered.
import { invoke } from "@tauri-apps/api/core";

export type Engine = { port: number; token: string };
export const inTauri = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

let engine: Engine | null = null;

export async function connect(restart = false): Promise<Engine> {
  if (inTauri) {
    engine = await invoke<Engine>(restart ? "restart_engine" : "engine_info");
    return engine;
  }
  const q = new URLSearchParams(location.search);
  const port = q.get("port") ?? localStorage.getItem("engine.port");
  const token = q.get("token") ?? localStorage.getItem("engine.token");
  if (!port || !token) throw new Error("Open with ?port=…&token=… (browser testing) or run the desktop app.");
  localStorage.setItem("engine.port", port);
  localStorage.setItem("engine.token", token);
  engine = { port: Number(port), token };
  return engine;
}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function call<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
  if (!engine) await connect();
  let res: Response;
  try {
    res = await fetch(`http://127.0.0.1:${engine!.port}/api${path}`, {
      method,
      headers: { "X-SEO-Studio-Token": engine!.token, ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("The engine is not answering.", 0);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError((data as { error?: string }).error ?? `Error ${res.status}`, res.status);
  return data as T;
}

export const get = <T>(path: string) => call<T>("GET", path);
export const post = <T>(path: string, body: unknown) => call<T>("POST", path, body);

/** Run a tool as a background job and wait for its result. */
export async function runTool<T>(site: string, tool: string, args: Record<string, unknown> = {}): Promise<T> {
  const { job } = await post<{ job: string }>(`/sites/${site}/run/${tool}`, args);
  for (;;) {
    await new Promise((r) => setTimeout(r, 800));
    const st = await get<{ status: string; result?: T; error?: string }>(`/jobs/${job}`);
    if (st.status === "done") {
      const err = (st.result as { error?: string } | undefined)?.error;
      if (err) throw new ApiError(err, 500);
      return st.result as T;
    }
    if (st.status === "error") throw new ApiError(st.error ?? "The tool failed", 500);
  }
}

/** Tools that return a list are saved as {"items": [...]}; accept both. */
export const listOf = <T>(result: unknown): T[] =>
  Array.isArray(result) ? (result as T[]) : Array.isArray((result as { items?: unknown })?.items) ? ((result as { items: T[] }).items) : [];

/** "https://www.example.com/a" → "/a" for the site's own domain (with or without www.); other addresses stay full. */
export function sitePath(url: string, domain: string) {
  const host = (u: string) => u.replace(/^https?:\/\//, "").replace(/^www\./, "").replace(/\/$/, "");
  if (!/^https?:\/\//.test(url)) return url || "/";
  const h = host(domain), rest = host(url);
  return rest === h ? "/" : rest.startsWith(h + "/") ? rest.slice(h.length).split(/[?#]/)[0] || "/" : url;
}

// ---- data shapes (as the engine sends them) ----
export type SiteSummary = { id: string; name: string; domain: string; country: string; last_monthly_report: string | null; changes: number };
export type Profile = {
  id: string; name: string; domain: string; search_console_property: string; ga4_property_id: string;
  country: string; language: string; [k: string]: unknown;
};
export type Change = { id?: number; date: string; page: string; what: string; keyword: string };
export type SiteDetail = { profile: Profile; lessons: string[]; changes: Change[]; reports_folder: string };
export type Day = { date: string; clicks: number; impressions: number; ctr: number; position: number };
export type Run = { id: number; site: string | null; kind: string; created: string; params: Record<string, unknown>; file: string; result?: any };
export type Pair = [number, number, string?];
export type Row = { key: string; clicks: Pair; impressions: Pair; ctr_pct: Pair; position: [number | null, number | null] };
export type Monthly = {
  site: string; before: string; after: string; days: number; report_file?: string; error?: string;
  search_console?: { totals: { clicks: Pair; impressions: Pair; ctr_pct: Pair; position: Pair }; pages: Row[]; top_queries: Row[]; note?: string };
  bing?: { note?: string; totals?: { before: { clicks: number }; after: { clicks: number } } };
};
export type Indexing = { checked: number; indexed: number; not_indexed: { url: string; coverage: string; verdict: string }[]; all: { url: string; verdict: string | null; coverage: string | null }[] };
export type ChangeResult = Change & {
  result?: string; note?: string; after_days?: number;
  before?: { clicks_per_day: number; ctr_pct: number; position: number };
  after?: { clicks_per_day: number; ctr_pct: number; position: number };
};
export type Setup = {
  data_folder: string; pagespeed_key: boolean;
  google?: { signed_in_as?: string; search_console_properties?: string[]; connected?: boolean; next_step?: string };
  bing?: { key: boolean; sites?: string[]; note?: string };
  providers: { search: string[]; plugins: string[]; plugin_errors: string[] };
  sites: Record<string, { search_console?: boolean; ga4?: boolean | string | null }>;
};
