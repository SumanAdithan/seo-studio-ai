"""What I changed on a site, and what happened to that page's numbers afterwards."""
import json
from datetime import date, datetime

from . import site as s
from .compare import Stats, total
from .dates import around
from .google import Google


def _file(site: str):
    return s.folder(site) / "memory.json"


def load(site: str) -> dict:
    f = _file(site)
    data = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    data.setdefault("changes", [])
    data.setdefault("lessons", [])
    return data


def _save(site: str, data: dict) -> None:
    _file(site).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def log_change(site: str, page: str, what: str, keyword: str = "", day: str | None = None) -> dict:
    data = load(site)
    change = {
        "id": max((c["id"] for c in data["changes"]), default=0) + 1,
        "date": day or date.today().isoformat(),
        "page": page, "what": what, "keyword": keyword,
    }
    datetime.strptime(change["date"], "%Y-%m-%d")
    data["changes"].append(change)
    _save(site, data)
    return change


def add_lesson(site: str, lesson: str) -> list[str]:
    data = load(site)
    if lesson not in data["lessons"]:
        data["lessons"].append(lesson)
        _save(site, data)
    return data["lessons"]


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
