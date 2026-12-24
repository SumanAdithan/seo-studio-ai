"""The monthly check: everything from Search Console and GA4 that matters for SEO, two equal periods,
saved as a readable Markdown report. Each part fails on its own, so one missing permission never hides the rest."""
from datetime import date

from . import bing, db
from . import site as s
from .compare import Pair, join, pct, total
from .dates import Range, compare_ranges
from .google import Google, GoogleError

GA4_METRICS = ["sessions", "engagedSessions", "keyEvents", "userEngagementDuration", "newUsers"]
POSITION_GROUPS = [("top 3", 0, 3.5), ("4–10 (page 1)", 3.5, 10.5), ("11–20 (page 2)", 10.5, 20.5), ("21+", 20.5, 9999)]


def _both(g: Google, prop: str, before: Range, after: Range, dims: list[str], limit: int, kind: str = "web"):
    return g.search(prop, before, dims, limit, kind), g.search(prop, after, dims, limit, kind)


def _totals(rows_b: list, rows_a: list) -> dict:
    b, a = total(rows_b), total(rows_a)
    return {
        "clicks": [int(b.clicks), int(a.clicks), pct(b.clicks, a.clicks)],
        "impressions": [int(b.impressions), int(a.impressions), pct(b.impressions, a.impressions)],
        "ctr_pct": [round(b.ctr * 100, 2), round(a.ctr * 100, 2)],
        "position": [round(b.position, 1), round(a.position, 1)],
    }


def _short(profile: s.Profile, pair: Pair) -> dict:
    d = pair.as_dict()
    d["key"] = s.page_path(profile, pair.key)
    return d


def _groups(rows: list[dict]) -> dict:
    """How many searches (and their clicks) sit in each position group."""
    out = {name: {"searches": 0, "clicks": 0, "impressions": 0} for name, _, _ in POSITION_GROUPS}
    for r in rows:
        for name, lo, hi in POSITION_GROUPS:
            if lo <= r["position"] < hi:
                out[name]["searches"] += 1
                out[name]["clicks"] += int(r["clicks"])
                out[name]["impressions"] += int(r["impressions"])
                break
    return out


def _brand(rows: list[dict], terms: list[str]) -> dict:
    terms = [t.lower() for t in terms]
    brand = [r for r in rows if any(t in r["keys"][0].lower() for t in terms)]
    other = [r for r in rows if r not in brand]
    return {"brand": _sum(brand), "other": _sum(other)}


def _sum(rows: list[dict]) -> dict:
    return {"clicks": int(sum(r["clicks"] for r in rows)), "impressions": int(sum(r["impressions"] for r in rows))}


def _daily(rows: list[dict]) -> dict:
    """Last 7 days vs the 7 before, inside the 'after' period, to catch fresh dips."""
    rows = sorted(rows, key=lambda r: r["keys"][0])
    last, prev = rows[-7:], rows[-14:-7]
    c_last, c_prev = sum(r["clicks"] for r in last), sum(r["clicks"] for r in prev)
    i_last, i_prev = sum(r["impressions"] for r in last), sum(r["impressions"] for r in prev)
    best = max(rows, key=lambda r: r["clicks"], default=None)
    return {
        "days": [{"date": r["keys"][0], "clicks": int(r["clicks"]), "impressions": int(r["impressions"])} for r in rows],
        "last_7_vs_previous_7": {"clicks": [int(c_prev), int(c_last), pct(c_prev, c_last)],
                                 "impressions": [int(i_prev), int(i_last), pct(i_prev, i_last)]},
        "best_day": {"date": best["keys"][0], "clicks": int(best["clicks"])} if best else None,
    }


def _competing(profile: s.Profile, rows: list[dict]) -> list[dict]:
    """Searches where two or more of our pages get shown: they may be competing with each other."""
    by_query: dict[str, list[dict]] = {}
    for r in rows:
        by_query.setdefault(r["keys"][0], []).append(r)
    out = []
    for q, items in by_query.items():
        items = [i for i in items if i["impressions"] >= 5]
        if len(items) >= 2:
            out.append({"query": q, "pages": [{"page": s.page_path(profile, i["keys"][1]), "impressions": int(i["impressions"]),
                                                "position": round(i["position"], 1)} for i in sorted(items, key=lambda i: -i["impressions"])]})
    return sorted(out, key=lambda o: -sum(p["impressions"] for p in o["pages"]))[:10]


def _ga4_table(rows: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for row in rows:
        key = " / ".join(row["dims"]) if row["dims"] else "(all)"
        item = out.setdefault(key, {"key": key, "before": {}, "after": {}})
        m = dict(row["metrics"])
        if m.get("sessions") and "userEngagementDuration" in m:
            m["engagement_seconds_per_session"] = round(m["userEngagementDuration"] / m["sessions"], 1)
        item[row["range"]] = m
    items = list(out.values())
    lead = lambda i: max(i["after"].get("sessions", i["after"].get("eventCount", 0)), i["before"].get("sessions", i["before"].get("eventCount", 0)))  # noqa: E731
    return sorted(items, key=lead, reverse=True)


def _part(store: dict, name: str, fn) -> None:
    try:
        store[name] = fn()
    except GoogleError as err:
        store.setdefault("errors", {})[name] = str(err)


def build(g: Google, profile: s.Profile, days: int = 28, end: date | None = None) -> dict:
    before, after = compare_ranges(days, end)
    prop = profile.search_console_property
    sc: dict = {}

    q_b, q_a = _both(g, prop, before, after, ["query"], 5000)
    queries = join(q_b, q_a)
    _part(sc, "totals", lambda: _totals(*_both(g, prop, before, after, [], 1)))
    _part(sc, "pages", lambda: [_short(profile, p) for p in join(*_both(g, prop, before, after, ["page"], 1000))[:30]])
    sc["top_queries"] = [p.as_dict() for p in queries[:40]]
    sc["new_queries"] = [p.as_dict() for p in queries if p.is_new and p.after.impressions >= 5][:20]
    sc["position_groups"] = {"before": _groups(q_b), "after": _groups(q_a)}
    sc["note"] = ("Search-level tables (positions, by name vs other, searches) only include searches Google shares; "
                  "rare searches are hidden for privacy, so they add up to less than the totals.")
    if profile.brand_terms:
        sc["brand_vs_other"] = {"before": _brand(q_b, profile.brand_terms), "after": _brand(q_a, profile.brand_terms)}
    _part(sc, "countries", lambda: [p.as_dict() for p in join(*_both(g, prop, before, after, ["country"], 50))[:10]])
    _part(sc, "devices", lambda: [p.as_dict() for p in join(*_both(g, prop, before, after, ["device"], 10))])
    _part(sc, "daily", lambda: _daily(g.search(prop, after, ["date"], 400)))
    _part(sc, "search_appearance", lambda: [p.as_dict() for p in join(*_both(g, prop, before, after, ["searchAppearance"], 20))])
    _part(sc, "competing_pages", lambda: _competing(profile, g.search(prop, after, ["query", "page"], 5000)))
    _part(sc, "image_search", lambda: {
        "totals": _totals(*_both(g, prop, before, after, [], 1, "image")),
        "pages": [_short(profile, p) for p in join(*_both(g, prop, before, after, ["page"], 50, "image"))[:10]],
        "queries": [p.as_dict() for p in join(*_both(g, prop, before, after, ["query"], 200, "image"))[:15]],
    })
    _part(sc, "discover", lambda: _totals(*_both(g, prop, before, after, [], 1, "discover")))
    _part(sc, "sitemaps", lambda: [{
        "path": m.get("path"), "last_read": (m.get("lastDownloaded") or "")[:10], "errors": int(m.get("errors", 0)),
        "warnings": int(m.get("warnings", 0)), "pending": m.get("isPending", False),
        "submitted": sum(int(c.get("submitted", 0)) for c in m.get("contents", [])),
    } for m in g.sitemaps(prop)])

    ga4: dict = {}
    if profile.ga4_property_id:
        pid, rngs, ex = profile.ga4_property_id, [("before", before), ("after", after)], profile.exclude_cities
        _part(ga4, "channels", lambda: _ga4_table(g.ga4(pid, rngs, ["sessionDefaultChannelGroup"], GA4_METRICS, ex)))
        _part(ga4, "sources", lambda: _ga4_table(g.ga4(pid, rngs, ["sessionSource", "sessionMedium"], GA4_METRICS, ex, limit=30))[:20])
        _part(ga4, "landing_pages", lambda: _ga4_table(g.ga4(pid, rngs, ["landingPage"], GA4_METRICS, ex, limit=60))[:30])
        _part(ga4, "google_visitors_landing_pages", lambda: _ga4_table(
            g.ga4(pid, rngs, ["landingPage"], GA4_METRICS, ex, limit=40, only_channel="Organic Search"))[:20])
        _part(ga4, "events", lambda: _ga4_table(g.ga4(pid, rngs, ["eventName"], ["eventCount"], ex, limit=60, order_by="eventCount")))
        _part(ga4, "new_vs_returning", lambda: _ga4_table(g.ga4(pid, rngs, ["newVsReturning"], GA4_METRICS, ex)))
        _part(ga4, "devices", lambda: _ga4_table(g.ga4(pid, rngs, ["deviceCategory"], GA4_METRICS, ex)))

    bing_data: dict = {}
    if bing.KEY_FILE.exists():
        try:
            bing_data = bing.site_report(profile.domain.rstrip("/") + "/", before, after)
        except bing.BingError as err:
            bing_data = {"error": str(err)}

    _part(sc, "history_saved", lambda: save_history(g, profile))

    data = {
        "site": profile.id, "before": before.label(), "after": after.label(), "days": days,
        "search_console": sc, "ga4": ga4, "bing": bing_data, "owner_cities_excluded": profile.exclude_cities,
    }
    file = save_markdown(profile, data)
    data["report_file"] = str(file)
    # Keep the answer to Claude short: full tables live in the Markdown file.
    if "daily" in sc:
        sc["daily"] = {k: v for k, v in sc["daily"].items() if k != "days"}
    return data


def save_history(g: Google, profile: s.Profile, days: int = 480) -> int:
    """Search Console keeps 16 months: store every day's totals, so charts can show the whole history."""
    from datetime import timedelta

    end = date.today() - timedelta(days=3)
    rows = g.search(profile.search_console_property, Range(end - timedelta(days=days - 1), end), ["date"], 1000)
    return db.save_daily(profile.id, [{"date": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"],
                                       "ctr": r["ctr"], "position": r["position"]} for r in rows])


def _row(d: dict) -> str:
    c, i, r, p = d["clicks"], d["impressions"], d["ctr_pct"], d["position"]
    return (f"| {d['key']} | {c[0]} → {c[1]} | {i[0]} → {i[1]} | {r[0]}% → {r[1]}% | "
            f"{p[0] if p[0] is not None else '–'} → {p[1] if p[1] is not None else '–'} |")


def _sc_table(lines: list, title: str, rows: list[dict]) -> None:
    if rows:
        lines += [f"## {title}", "", "| | Clicks | Impressions | Click rate | Position |", "|---|---|---|---|---|"]
        lines += [_row(d) for d in rows] + [""]


def _totals_lines(t: dict) -> list[str]:
    return [f"- Clicks: {t['clicks'][0]} → {t['clicks'][1]} ({t['clicks'][2]})",
            f"- Impressions: {t['impressions'][0]} → {t['impressions'][1]} ({t['impressions'][2]})",
            f"- Click rate: {t['ctr_pct'][0]}% → {t['ctr_pct'][1]}%",
            f"- Average position: {t['position'][0]} → {t['position'][1]}", ""]


def _ga4_lines(lines: list, title: str, items: list[dict], events: bool = False) -> None:
    if not items:
        return
    if events:
        lines += [f"## {title}", "", "| Event | Count |", "|---|---|"]
        for it in items:
            lines.append(f"| {it['key']} | {it['before'].get('eventCount', 0):.0f} → {it['after'].get('eventCount', 0):.0f} |")
    else:
        lines += [f"## {title}", "", "| | Sessions | Engaged | Key events | Engagement s/session | New users |", "|---|---|---|---|---|---|"]
        for it in items:
            b, a = it["before"], it["after"]
            lines.append(
                f"| {it['key']} | {b.get('sessions', 0):.0f} → {a.get('sessions', 0):.0f} | "
                f"{b.get('engagedSessions', 0):.0f} → {a.get('engagedSessions', 0):.0f} | "
                f"{b.get('keyEvents', 0):.0f} → {a.get('keyEvents', 0):.0f} | "
                f"{b.get('engagement_seconds_per_session', 0)} → {a.get('engagement_seconds_per_session', 0)} | "
                f"{b.get('newUsers', 0):.0f} → {a.get('newUsers', 0):.0f} |")
    lines.append("")


def save_markdown(profile: s.Profile, data: dict):
    sc, ga4 = data["search_console"], data["ga4"]
    lines = [f"# {profile.name}: SEO check {date.today():%Y-%m-%d}", "",
             f"Before: {data['before']} · After: {data['after']} ({data['days']} days each)", ""]
    if "totals" in sc:
        lines += ["## Google search totals"] + _totals_lines(sc["totals"])
    if "daily" in sc:
        d = sc["daily"]["last_7_vs_previous_7"]
        lines += ["## Last 7 days vs the 7 before",
                  f"- Clicks: {d['clicks'][0]} → {d['clicks'][1]} ({d['clicks'][2]})",
                  f"- Impressions: {d['impressions'][0]} → {d['impressions'][1]} ({d['impressions'][2]})", ""]
    if sc.get("note"):
        lines += [f"_{sc['note']}_", ""]
    if sc.get("position_groups"):
        lines += ["## Searches by position", "", "| Position | Searches | Clicks |", "|---|---|---|"]
        for name in sc["position_groups"]["after"]:
            b, a = sc["position_groups"]["before"][name], sc["position_groups"]["after"][name]
            lines.append(f"| {name} | {b['searches']} → {a['searches']} | {b['clicks']} → {a['clicks']} |")
        lines.append("")
    if sc.get("brand_vs_other"):
        bv = sc["brand_vs_other"]
        lines += ["## Searched by name vs other searches",
                  f"- By name: {bv['before']['brand']['clicks']} → {bv['after']['brand']['clicks']} clicks",
                  f"- Other searches: {bv['before']['other']['clicks']} → {bv['after']['other']['clicks']} clicks", ""]
    _sc_table(lines, "Pages", sc.get("pages", []))
    _sc_table(lines, "Top searches", sc.get("top_queries", []))
    _sc_table(lines, "New searches", sc.get("new_queries", []))
    if sc.get("competing_pages"):
        lines += ["## Searches where several of our pages compete", ""]
        for c in sc["competing_pages"]:
            lines.append(f"- **{c['query']}**: " + ", ".join(f"{p['page']} ({p['impressions']} impr, pos {p['position']})" for p in c["pages"]))
        lines.append("")
    _sc_table(lines, "Countries", sc.get("countries", []))
    _sc_table(lines, "Devices", sc.get("devices", []))
    _sc_table(lines, "Search appearance (rich results)", sc.get("search_appearance", []))
    if sc.get("image_search"):
        lines += ["## Google Images"] + _totals_lines(sc["image_search"]["totals"])
        _sc_table(lines, "Google Images: pages", sc["image_search"]["pages"])
        _sc_table(lines, "Google Images: searches", sc["image_search"]["queries"])
    if sc.get("discover"):
        lines += ["## Google Discover"] + _totals_lines(sc["discover"])
    if sc.get("sitemaps"):
        lines += ["## Sitemaps", ""]
        lines += [f"- {m['path']}: last read {m['last_read'] or 'never'}, {m['submitted']} URLs, "
                  f"{m['errors']} errors, {m['warnings']} warnings" for m in sc["sitemaps"]] + [""]
    _ga4_lines(lines, "GA4 channels", ga4.get("channels", []))
    _ga4_lines(lines, "GA4 sources", ga4.get("sources", []))
    _ga4_lines(lines, "GA4 landing pages (all visitors)", ga4.get("landing_pages", []))
    _ga4_lines(lines, "GA4 landing pages (visitors from Google)", ga4.get("google_visitors_landing_pages", []))
    _ga4_lines(lines, "GA4 events (downloads, errors…)", ga4.get("events", []), events=True)
    _ga4_lines(lines, "GA4 new vs returning", ga4.get("new_vs_returning", []))
    _ga4_lines(lines, "GA4 devices", ga4.get("devices", []))
    b = data.get("bing") or {}
    if b:
        lines += ["## Bing (also feeds ChatGPT search, Copilot, Yahoo, DuckDuckGo)", ""]
        if b.get("error"):
            lines.append(f"Not available: {b['error']}")
        elif b.get("empty"):
            lines.append(b["note"])
        else:
            t = b["totals"]
            lines += [f"- Clicks: {t['before']['clicks']} → {t['after']['clicks']} ({pct(t['before']['clicks'], t['after']['clicks'])})",
                      f"- Impressions: {t['before']['impressions']} → {t['after']['impressions']} "
                      f"({pct(t['before']['impressions'], t['after']['impressions'])})", ""]
            for title, key in (("Bing searches", "queries"), ("Bing pages", "pages")):
                if b.get(key):
                    lines += [f"### {title}", "", "| | Clicks | Impressions | Position |", "|---|---|---|---|"]
                    lines += [f"| {s.page_path(profile, row['key'])} | {row['clicks'][0]} → {row['clicks'][1]} | "
                              f"{row['impressions'][0]} → {row['impressions'][1]} | "
                              f"{row['position'][0] if row['position'][0] is not None else '–'} → "
                              f"{row['position'][1] if row['position'][1] is not None else '–'} |" for row in b[key]]
                    lines.append("")
            lines.append(f"_{b['note']}_")
        lines.append("")
    for part, store in (("Search Console", sc), ("GA4", ga4)):
        for name, err in store.get("errors", {}).items():
            lines.append(f"- {part} {name} not available: {err}")
    if data["owner_cities_excluded"]:
        lines.append(f"\nGA4 numbers leave out visitors from: {', '.join(data['owner_cities_excluded'])}.")
    folder = s.folder(profile.id) / "reports"
    folder.mkdir(exist_ok=True)
    file = folder / f"{date.today():%Y-%m-%d}.md"
    file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return file
