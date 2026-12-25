import type { Day } from "./api";

const nf = new Intl.NumberFormat("en-US");
export const n = (v: number | null | undefined, digits = 0) =>
  v == null || Number.isNaN(v) ? "—" : digits ? v.toFixed(digits) : nf.format(Math.round(v));

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function shortDate(iso: string | null | undefined, withYear = false) {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${MONTHS[m - 1]} ${d}${withYear ? `, ${y}` : ""}`;
}

export function dateTime(iso: string) {
  const d = new Date(iso);
  return d.toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
}

export type Month = { key: string; label: string; clicks: number; impressions: number; lastDay: string };

/** Daily Search Console rows → the last `count` calendar months (oldest first). */
export function byMonth(days: Day[], count = 12): Month[] {
  const map = new Map<string, Month>();
  for (const d of days) {
    const key = d.date.slice(0, 7);
    const m = map.get(key) ?? { key, label: MONTHS[Number(key.slice(5)) - 1], clicks: 0, impressions: 0, lastDay: d.date };
    m.clicks += d.clicks;
    m.impressions += d.impressions;
    if (d.date > m.lastDay) m.lastDay = d.date;
    map.set(key, m);
  }
  return [...map.values()].sort((a, b) => a.key.localeCompare(b.key)).slice(-count);
}

/** Change in percent, as the engine writes it ("+19%"), or computed. */
export function pct(before: number, after: number) {
  if (!before) return after ? "new" : "0%";
  const v = Math.round(((after - before) / before) * 100);
  return `${v > 0 ? "+" : ""}${v}%`;
}

export const signed = (v: number) => (v > 0 ? `+${n(v)}` : v < 0 ? `−${n(-v)}` : "0");

/** ▲ = better, ▼ = worse (for position a smaller number is better); arrow + text, never colour alone. */
export function delta(before: number, after: number, lowerIsBetter = false) {
  const diff = after - before;
  const good = lowerIsBetter ? diff < 0 : diff > 0;
  return { cls: diff === 0 ? "muted" : good ? "up" : "down", arrow: diff === 0 ? "" : good ? "▲" : "▼" };
}
