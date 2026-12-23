"""Find the easiest wins in Search Console data: page-2 searches, low click rates, drops, new searches."""
from datetime import date

from . import memory
from . import site as s
from .compare import join
from .dates import compare_ranges
from .google import Google

# Rough click rate a result usually gets at each position. Only used to flag "much lower than usual".
TYPICAL_CTR = [(1, 0.28), (2, 0.15), (3, 0.11), (5, 0.07), (10, 0.03), (20, 0.01)]


def typical_ctr(position: float) -> float:
    for limit, rate in TYPICAL_CTR:
        if position <= limit:
            return rate
    return 0.005


def find(g: Google, profile: s.Profile, days: int = 28, end: date | None = None, min_impressions: int = 15) -> dict:
    before, after = compare_ranges(days, end)
    prop = profile.search_console_property
    qp_after = g.search(prop, after, ["query", "page"], 5000)
    queries = join(g.search(prop, before, ["query"], 5000), g.search(prop, after, ["query"], 5000))
    pages = join(g.search(prop, before, ["page"], 1000), g.search(prop, after, ["page"], 1000))
    recent = memory.recent_pages(profile.id, within_days=28)

    # Which page Google shows for each search (the one with most impressions)
    best_page: dict[str, tuple[str, float]] = {}
    for row in qp_after:
        q, page = row["keys"]
        if row["impressions"] > best_page.get(q, ("", -1))[1]:
            best_page[q] = (s.page_path(profile, page), row["impressions"])

    def item(p, reason: str) -> dict:
        d = p.as_dict()
        page = best_page.get(p.key, ("?", 0))[0]
        d.update(page=page, reason=reason)
        if page in recent:
            d["recently_changed"] = recent[page]
        return d

    page2, low_ctr, new = [], [], []
    for p in queries:
        a = p.after
        if a.impressions < min_impressions:
            continue
        if 8 <= a.position <= 20:
            page2.append(item(p, f"position {a.position:.1f}: page 2, one push from page 1"))
        expected = typical_ctr(a.position)
        if a.position <= 10 and a.ctr < expected / 2:
            low_ctr.append(item(p, f"click rate {a.ctr * 100:.1f}% at position {a.position:.1f}; usually about {expected * 100:.0f}%"))
        if p.is_new:
            new.append(item(p, "new search this period"))

    dropped = []
    for p in pages:
        b, a = p.before, p.after
        if b.clicks >= 5 and a.clicks <= b.clicks * 0.5:
            dropped.append({**p.as_dict(), "key": s.page_path(profile, p.key), "reason": "clicks halved or worse"})
        elif b.impressions >= 30 and a.impressions and a.position - b.position >= 3:
            dropped.append({**p.as_dict(), "key": s.page_path(profile, p.key),
                            "reason": f"position {b.position:.1f} → {a.position:.1f}"})

    by_imp = lambda d: -d["impressions"][1]  # noqa: E731
    return {
        "period": after.label(),
        "page_two": sorted(page2, key=by_imp)[:20],
        "low_click_rate": sorted(low_ctr, key=by_imp)[:15],
        "new_searches": sorted(new, key=by_imp)[:15],
        "dropped_pages": dropped[:10],
        "note": "Pages marked recently_changed were edited in the last 4 weeks: wait before changing them again.",
    }
