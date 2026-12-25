import { useCallback, useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../api";
import imgEngine from "../assets/img/engine-stopped.webp";
import imgOffline from "../assets/img/offline.webp";
import imgSignin from "../assets/img/signin-expired.webp";

/** Load data from the engine; `reload` fetches again. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [state, set] = useState<{ data?: T; error?: ApiError | Error; loading: boolean }>({ loading: true });
  const run = useCallback(() => {
    set((s) => ({ ...s, loading: true }));
    load().then(
      (data) => set({ data, loading: false }),
      (error) => set({ error, loading: false }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(run, [run]);
  return { ...state, reload: run };
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="state" role="status">
      <div className="spin" aria-hidden="true" />
      <p>{label}</p>
    </div>
  );
}

export function Empty({ img, title, children, action }: { img: string; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="state">
      <img src={img} alt="" />
      <h2>{title}</h2>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

/** A problem from the engine, shown with the right picture and a way forward. */
export function Problem({ error, retry }: { error: Error; retry?: () => void }) {
  const msg = error.message;
  const status = error instanceof ApiError ? error.status : -1;
  const signin = /sign.?in|token|expired|credentials|login|invalid_grant/i.test(msg);
  const offline = /network|connection|resolve|offline|timed out|getaddrinfo/i.test(msg);
  const engine = status === 0;
  const img = engine ? imgEngine : signin ? imgSignin : offline ? imgOffline : imgEngine;
  const title = engine ? "The engine is not running" : signin ? "Google sign-in needs a refresh" : offline ? "No internet right now" : "Something went wrong";
  return (
    <Empty img={img} title={title} action={retry && <button className="btn ghost" onClick={retry}>Try again</button>}>
      {signin ? "Open Settings and press Sign in again. Your data is safe." : msg}
    </Empty>
  );
}

export function Toast({ text, error, onDone }: { text: string; error?: boolean; onDone: () => void }) {
  useEffect(() => {
    const t = setTimeout(onDone, error ? 8000 : 4000);
    return () => clearTimeout(t);
  }, [text, error, onDone]);
  return (
    <div className={`toast${error ? " err" : ""}`} role="status">
      {text}
    </div>
  );
}

export function Modal({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <h2 style={{ fontSize: 22 }}>{title}</h2>
        {children}
      </div>
    </div>
  );
}

export function Delta({ before, after, lowerIsBetter, suffix }: { before: number; after: number; lowerIsBetter?: boolean; suffix?: ReactNode }) {
  const diff = after - before;
  const good = lowerIsBetter ? diff < 0 : diff > 0;
  if (!diff) return <span className="muted">no change</span>;
  return (
    <span className={good ? "up" : "down"}>
      {good ? "▲" : "▼"} {suffix}
    </span>
  );
}
