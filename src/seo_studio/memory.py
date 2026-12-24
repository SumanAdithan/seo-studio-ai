"""What I changed on a site, and what happened to that page's numbers afterwards."""
import json
from datetime import date, datetime

from . import db
from . import site as s
from .compare import Stats, total
from .dates import around
from .google import Google


def _import_json(site: str) -> None:
    """One-time import of an older memory.json (the file itself is left as it is, as a backup)."""
    key = f"imported_memory:{site}"
    if db.one("SELECT value FROM meta WHERE key = ?", (key,)):
        return
    try:
        f = s.folder(site) / "memory.json"
    except ValueError:
        return
    if f.exists():
        data = json.loads(f.read_text(encoding="utf-8"))
        with db.connect() as con:
            for c in data.get("changes", []):
                con.execute("INSERT INTO changes (site, date, page, what, keyword) VALUES (?, ?, ?, ?, ?)",
                            (site, c["date"], c["page"], c["what"], c.get("keyword", "")))
            for lesson in data.get("lessons", []):
                con.execute("INSERT OR IGNORE INTO lessons (site, text, created) VALUES (?, ?, ?)", (site, lesson, db.now()))
    db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, db.now()))


def load(site: str) -> dict:
    _import_json(site)
    changes = db.rows("SELECT id, date, page, what, keyword FROM changes WHERE site = ? ORDER BY date, id", (site,))
    lessons = [r["text"] for r in db.rows("SELECT text FROM lessons WHERE site = ? ORDER BY id", (site,))]
    return {"changes": changes, "lessons": lessons}


def log_change(site: str, page: str, what: str, keyword: str = "", day: str | None = None) -> dict:
    _import_json(site)
    day = day or date.today().isoformat()
    datetime.strptime(day, "%Y-%m-%d")
    cid = db.execute("INSERT INTO changes (site, date, page, what, keyword) VALUES (?, ?, ?, ?, ?)",
                     (site, day, page, what, keyword))
    return {"id": cid, "date": day, "page": page, "what": what, "keyword": keyword}


def add_lesson(site: str, lesson: str) -> list[str]:
    _import_json(site)
    db.execute("INSERT OR IGNORE INTO lessons (site, text, created) VALUES (?, ?, ?)", (site, lesson, db.now()))
    return load(site)["lessons"]


def recent_pages(site: str, within_days: int = 28, today: date | None = None) -> dict[str, str]:
    today = today or date.today()
    out = {}
    for c in load(site)["changes"]:
        if (today - date.fromisoformat(c["date"])).days <= within_days:
            out[c["page"]] = f"{c['date']}: {c['what']}"
    return out


def _per_day(st: Stats, days: int) -> dict:
    return {"clicks_per_day": round(st.clicks / days, 2), "impressions_per_day": round(st.impressions / days, 1),
            "ctr_pct": round(st.ctr * 100, 2), "position": round(st.position, 1)}


def results(g: Google, profile: s.Profile, today: date | None = None) -> list[dict]:
    """Each logged change: the page's numbers in the 4 weeks before vs the weeks after (per day, so lengths can differ)."""
    out = []
    for c in load(profile.id)["changes"]:
        before, after = around(date.fromisoformat(c["date"]), today=today)
        item = {**c}
        if after is None:
            item["result"] = "too early: under 7 days of data since the change"
            out.append(item)
            continue
        url = c["page"] if c["page"].startswith("http") else profile.domain + c["page"]
        flt = [{"filters": [{"dimension": "page", "operator": "equals", "expression": url}]}]
        rows_b = g.search_filtered(profile.search_console_property, before, flt)
        rows_a = g.search_filtered(profile.search_console_property, after, flt)
        b, a = total(rows_b), total(rows_a)
        item["before"] = _per_day(b, before.days)
        item["after"] = _per_day(a, after.days)
        item["after_days"] = after.days
        if after.days < 21:
            item["note"] = f"only {after.days} days after the change: an early look, check again later"
        out.append(item)
    return out
