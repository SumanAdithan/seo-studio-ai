import { useId, useState } from "react";
import { n, type Month } from "../format";

/** A round axis maximum and 4 grid steps. */
function scale(max: number) {
  if (max <= 0) return { top: 4, steps: [0, 1, 2, 3, 4] };
  const raw = max / 4;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  return { top: step * 4, steps: [0, 1, 2, 3, 4].map((i) => i * step) };
}

/** Clicks per month as bars, with numbered dots for the changes logged that month. */
export function MonthlyBars({ months, changes, partialDay }: { months: Month[]; changes: Record<string, number>; partialDay?: string }) {
  const id = useId();
  const [hover, setHover] = useState<number | null>(null);
  const W = 720, base = 200, top = 40, left = 44, slot = (W - left - 5) / Math.max(months.length, 1);
  const { top: max, steps } = scale(Math.max(...months.map((m) => m.clicks), 1));
  const y = (v: number) => base - (v / max) * (base - top);
  const peak = months.reduce((b, m, i) => (m.clicks > months[b].clicks ? i : b), 0);
  const label = months.map((m) => `${m.label} ${n(m.clicks)}`).join(", ");
  return (
    <div style={{ position: "relative" }}>
      <svg viewBox={`0 0 ${W} 232`} style={{ width: "100%", height: "auto", display: "block" }} role="img" aria-label={`Google clicks per month: ${label}`}>
        <defs>
          <linearGradient id={`${id}b`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FF8A4C" /><stop offset="1" stopColor="#C2410C" /></linearGradient>
        </defs>
        {steps.map((s) => (
          <g key={s}>
            <line x1={left} x2={W - 5} y1={y(s)} y2={y(s)} stroke={s ? "rgba(255,255,255,.06)" : "rgba(255,255,255,.16)"} />
            <text x={left - 8} y={y(s) + 4} fontSize="12" fill="#8A8A93" textAnchor="end">{n(s)}</text>
          </g>
        ))}
        {months.map((m, i) => {
          const cx = left + slot * i + slot / 2, h = base - y(m.clicks), bw = Math.min(32, slot * 0.6);
          const c = changes[m.key] ?? 0;
          return (
            <g key={m.key} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
              <rect x={cx - slot / 2} y={top - 30} width={slot} height={base - top + 52} fill="transparent" />
              <rect x={cx - bw / 2} y={base - Math.max(h, 2)} width={bw} height={Math.max(h, 2)} rx={Math.min(8, h / 2)} fill={`url(#${id}b)`} opacity={hover == null || hover === i ? 1 : 0.55} />
              {(i === peak || i === months.length - 1) && m.clicks > 0 && (
                <text x={cx} y={base - h - 8} fontSize="12" fontWeight="600" fill="#F4F4F5" textAnchor="middle">{n(m.clicks)}</text>
              )}
              {c > 0 && (
                <>
                  <line x1={cx} x2={cx} y1={28} y2={base - h - 24} stroke="rgba(255,255,255,.35)" strokeDasharray="2 4" />
                  <circle cx={cx} cy={16} r={10} fill="#F4F4F5" />
                  <text x={cx} y={20} fontSize="11" fontWeight="700" fill="#141415" textAnchor="middle">{c}</text>
                </>
              )}
              <text x={cx} y={222} fontSize="12" fill="#8A8A93" textAnchor="middle">{m.label}</text>
            </g>
          );
        })}
      </svg>
      {hover != null && (
        <div className="tile small" style={{ position: "absolute", top: 0, left: `${((left + slot * hover + slot / 2) / W) * 100}%`, transform: "translate(-50%, -100%)", pointerEvents: "none", whiteSpace: "nowrap", boxShadow: "0 8px 24px rgba(0,0,0,.4)" }}>
          <b>{months[hover].label} {months[hover].key.slice(0, 4)}</b> · {n(months[hover].clicks)} clicks · {n(months[hover].impressions)} impressions
          {changes[months[hover].key] ? ` · ${changes[months[hover].key]} changes` : ""}
          {hover === months.length - 1 && partialDay ? ` · up to ${partialDay}` : ""}
        </div>
      )}
    </div>
  );
}

/** Impressions per month as a soft orange area. */
export function MonthlyLine({ months }: { months: Month[] }) {
  const id = useId();
  const W = 370, base = 150, top = 30, left = 50;
  const { top: max } = scale(Math.max(...months.map((m) => m.impressions), 1));
  const x = (i: number) => left + (i * (W - left - 23)) / Math.max(months.length - 1, 1);
  const y = (v: number) => base - (v / max) * (base - top);
  const pts = months.map((m, i) => `${x(i)},${y(m.impressions)}`).join(" ");
  const last = months[months.length - 1];
  if (!last) return null;
  return (
    <svg viewBox={`0 0 ${W} 180`} style={{ width: "100%", height: "auto", display: "block" }} role="img"
      aria-label={`Impressions per month: ${months.map((m) => `${m.label} ${n(m.impressions)}`).join(", ")}`}>
      <defs>
        <linearGradient id={`${id}a`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FF6B27" stopOpacity=".35" /><stop offset="1" stopColor="#FF6B27" stopOpacity="0" /></linearGradient>
      </defs>
      {[0, max / 2, max].map((s) => (
        <g key={s}>
          <line x1={left - 6} x2={W - 10} y1={y(s)} y2={y(s)} stroke={s ? "rgba(255,255,255,.06)" : "rgba(255,255,255,.16)"} />
          <text x={left - 12} y={y(s) + 4} fontSize="11" fill="#8A8A93" textAnchor="end">{n(s)}</text>
        </g>
      ))}
      <polygon points={`${x(0)},${base} ${pts} ${x(months.length - 1)},${base}`} fill={`url(#${id}a)`} />
      <polyline points={pts} fill="none" stroke="#FF6B27" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
      {months.map((m, i) => (
        <circle key={m.key} cx={x(i)} cy={y(m.impressions)} r="9" fill="transparent"><title>{`${m.label}: ${n(m.impressions)} impressions`}</title></circle>
      ))}
      <circle cx={x(months.length - 1)} cy={y(last.impressions)} r="5" fill="#FF6B27" stroke="#1C1C1F" strokeWidth="2" />
      <text x={x(months.length - 1) - 6} y={Math.max(y(last.impressions) - 12, 14)} fontSize="12" fontWeight="600" fill="#F4F4F5" textAnchor="end">{n(last.impressions)}</text>
      {months.map((m, i) => (i % 3 === 0 || i === months.length - 1) && (
        <text key={m.key} x={x(i)} y="170" fontSize="10" fill="#8A8A93" textAnchor="middle">{m.label}</text>
      ))}
    </svg>
  );
}

export function Sparkline({ values, width = 300, height = 80 }: { values: number[]; width?: number; height?: number }) {
  const id = useId();
  if (values.length < 2) return null;
  const max = Math.max(...values, 1);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 160},${38 - (v / max) * 34}`).join(" ");
  return (
    <svg width={width} height={height} viewBox="0 0 160 40" preserveAspectRatio="none" aria-hidden="true">
      <defs><linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FF6B27" stopOpacity=".4" /><stop offset="1" stopColor="#FF6B27" stopOpacity="0" /></linearGradient></defs>
      <polygon points={`0,40 ${pts} 160,40`} fill={`url(#${id}s)`} />
      <polyline points={pts} fill="none" stroke="#FF6B27" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

/** Two bars: before (grey) and after (green or red). */
export function BeforeAfter({ before, after }: { before: number; after: number }) {
  const max = Math.max(before, after, 1);
  const good = after >= before;
  return (
    <span style={{ display: "flex", flexDirection: "column", gap: 6 }} aria-hidden="true">
      <span style={{ height: 6, width: `${(before / max) * 100}%`, minWidth: 4, borderRadius: 3, background: "#3F3F46" }} />
      <span style={{ height: 6, width: `${(after / max) * 100}%`, minWidth: 4, borderRadius: 3, background: good ? "#4ADE80" : "#F87171" }} />
    </span>
  );
}
