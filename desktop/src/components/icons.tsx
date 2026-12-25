// Stroke icons (16–18 px), currentColor. Decorative unless a label is given next to them.
const P = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;

export const Icon = {
  projects: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="7" rx="2" /><rect x="3" y="14" width="7" height="7" rx="2" /><rect x="14" y="14" width="7" height="7" rx="2" /></svg>),
  dashboard: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M4 20V11M10 20V5M16 20v-6M21 20H3" /></svg>),
  changes: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>),
  reports: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M14 3H6v18h12V7z" /><path d="M14 3v4h4M9 13h6M9 17h6" /></svg>),
  pages: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01" /></svg>),
  settings: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M4 6h9M19 6h1M4 12h3M11 12h9M4 18h11M19 18h1" /><circle cx="16" cy="6" r="2.5" /><circle cx="9" cy="12" r="2.5" /><circle cx="17" cy="18" r="2.5" /></svg>),
  opportunities: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="5" /><circle cx="12" cy="12" r="1" /></svg>),
  competitors: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z" /><path d="M7 6H4a3 3 0 0 0 3 3M17 6h3a3 3 0 0 1-3 3" /></svg>),
  research: () => (<svg viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z" /></svg>),
  search: () => (<svg width="17" height="17" viewBox="0 0 24 24" {...P} aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>),
  down: () => (<svg width="14" height="14" viewBox="0 0 24 24" {...P} strokeWidth={2.5} aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>),
  plus: () => (<svg width="16" height="16" viewBox="0 0 24 24" {...P} strokeWidth={2.5} aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>),
  check: () => (<svg width="16" height="16" viewBox="0 0 24 24" {...P} strokeWidth={2.5} aria-hidden="true"><path d="M5 12l5 5 9-10" /></svg>),
  warn: () => (<svg width="22" height="22" viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M12 3l10 18H2z" /><path d="M12 10v5M12 18h.01" /></svg>),
  refresh: () => (<svg width="18" height="18" viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7" /></svg>),
  folder: () => (<svg width="16" height="16" viewBox="0 0 24 24" {...P} aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></svg>),
};
