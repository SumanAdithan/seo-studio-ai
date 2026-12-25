import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { connect, get, type SiteSummary } from "./api";

type Health = { ok: boolean; version: string; home: string };
type App = {
  status: "starting" | "ready" | "down";
  error?: string;
  health?: Health;
  sites: SiteSummary[];
  site?: SiteSummary;
  setSite: (id: string) => void;
  refresh: () => Promise<void>;
  restart: () => Promise<void>;
  toast: (text: string, error?: boolean) => void;
  note?: { text: string; error?: boolean };
  clearNote: () => void;
};

const Ctx = createContext<App | null>(null);
export const useApp = () => useContext(Ctx)!;

export function AppProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<App["status"]>("starting");
  const [error, setError] = useState<string>();
  const [health, setHealth] = useState<Health>();
  const [sites, setSites] = useState<SiteSummary[]>([]);
  const [siteId, setSiteId] = useState<string | null>(localStorage.getItem("site"));
  const [note, setNote] = useState<App["note"]>();

  const load = useCallback(async () => {
    const [h, list] = await Promise.all([get<Health>("/health"), get<SiteSummary[]>("/sites")]);
    setHealth(h);
    setSites(list);
  }, []);

  const boot = useCallback(async (restart = false) => {
    setStatus("starting");
    try {
      await connect(restart);
      await load();
      setStatus("ready");
    } catch (e) {
      setError(String((e as Error).message ?? e));
      setStatus("down");
    }
  }, [load]);

  useEffect(() => {
    boot();
  }, [boot]);

  const site = sites.find((s) => s.id === siteId) ?? sites[0];
  const value: App = {
    status, error, health, sites, site,
    setSite: (id) => {
      localStorage.setItem("site", id);
      setSiteId(id);
    },
    refresh: load,
    restart: () => boot(true),
    toast: (text, err) => setNote({ text, error: err }),
    note,
    clearNote: () => setNote(undefined),
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
