"""Bing Webmaster Tools keyword data (free, plain API key in secrets/bing-api-key.txt).
Numbers are Bing searches only: far fewer than Google, but fine for comparing keywords with each other."""
import math
from datetime import date, timedelta

import requests

from .site import SECRETS

KEY_FILE = SECRETS / "bing-api-key.txt"
API = "https://ssl.bing.com/webmaster/api.svc/json/"


class BingError(RuntimeError):
    pass


def _key() -> str:
    if not KEY_FILE.exists():
        raise BingError("No Bing key: Bing Webmaster Tools > Settings > API access > Generate API key, "
                        "then save it in secrets/bing-api-key.txt.")
    return KEY_FILE.read_text(encoding="utf-8").strip()


def _get(method: str, **params) -> object:
    r = requests.get(API + method, params={**params, "apikey": _key()}, timeout=30)
    if r.status_code >= 400:
        raise BingError(f"Bing said {r.status_code}: {r.text[:200]}")
    return r.json().get("d")


def last_months(n: int = 3, today: date | None = None) -> tuple[date, date]:
    """The last n full calendar months."""
    today = today or date.today()
    end = today.replace(day=1) - timedelta(days=1)
    start = end.replace(day=1)
    for _ in range(n - 1):
        start = (start - timedelta(days=1)).replace(day=1)
    return start, end


STOP = {"the", "and", "for", "with", "how", "online", "free", "a", "an", "to", "in", "of", "on", "my", "your"}
BLOCK = ("xxx", "porn", "sex", "nude", "blue video", "bluexxx")


def related_ok(query: str, candidate: str) -> bool:
    """Keep related keywords that share a real word with the query; drop unrelated and adult terms."""
    c = candidate.lower()
    if any(b in c for b in BLOCK):
        return False
    words = [w for w in query.lower().split() if len(w) >= 2 and w not in STOP]
    if not words or c == query.lower():
        return False
    cwords = c.split()
    # A word counts when the candidate has it or a form of it ("resize" ~ "resizer", "photo" ~ "photos")
    hits = sum(1 for w in words if any(cw.startswith(w[:5]) or w.startswith(cw[:5]) for cw in cwords if len(cw) >= 2))
    return hits >= math.ceil(len(words) * 2 / 3)


def keyword(q: str, country: str = "us", language: str = "en-US", months: int = 3) -> dict:
    """Average Bing searches per month over the last full months, plus the top related keywords."""
    start, end = last_months(months)
    span = dict(q=q, country=country, language=language, startDate=start.isoformat(), endDate=end.isoformat())
    d = _get("GetKeyword", **span) or {}
    related = _get("GetRelatedKeywords", **span) or []
    related = sorted(related, key=lambda r: -r.get("BroadImpressions", 0))
    return {
        "keyword": q,
        "per_month": round(d.get("Impressions", 0) / months),
        "per_month_broad": round(d.get("BroadImpressions", 0) / months),
        "related": [{"keyword": r["Query"], "per_month_broad": round(r.get("BroadImpressions", 0) / months)}
                    for r in related if r.get("Query") and related_ok(q, r["Query"])][:8],
        "months": f"{start:%b %Y} – {end:%b %Y}",
    }


def parse_date(value: str) -> date | None:
    """Bing dates look like '/Date(1782518400000)/' or '/Date(1782518400000-0700)/'."""
    import re
    from datetime import datetime, timezone

    m = re.search(r"Date\((-?\d+)", value or "")
    return datetime.fromtimestamp(int(m.group(1)) / 1000, tz=timezone.utc).date() if m else None


def _in(rows: list, rng) -> list:
    out = []
    for r in rows or []:
        d = parse_date(r.get("Date", ""))
        if d and rng.start <= d <= rng.end:
            out.append(r)
    return out


def _sum(rows: list) -> dict:
    clicks = sum(r.get("Clicks", 0) for r in rows)
    imps = sum(r.get("Impressions", 0) for r in rows)
    return {"clicks": int(clicks), "impressions": int(imps)}


def _by(rows: list, key: str) -> dict:
    """Group Bing rows (weekly) by query or page, with clicks, impressions and impression-weighted position."""
    out: dict[str, dict] = {}
    for r in rows:
        k = r.get(key, "")
        item = out.setdefault(k, {"clicks": 0, "impressions": 0, "_pos": 0.0})
        item["clicks"] += r.get("Clicks", 0)
        item["impressions"] += r.get("Impressions", 0)
        item["_pos"] += r.get("AvgImpressionPosition", 0) * r.get("Impressions", 0)
    for item in out.values():
        item["position"] = round(item.pop("_pos") / item["impressions"], 1) if item["impressions"] else None
    return out


def site_report(site_url: str, before, after, top: int = 15) -> dict:
    """Our own Bing numbers for two periods: totals, top searches and top pages. Empty while Bing has no data yet."""
    traffic = _get("GetRankAndTrafficStats", siteUrl=site_url) or []
    queries = _get("GetQueryStats", siteUrl=site_url) or []
    pages = _get("GetPageStats", siteUrl=site_url) or []
    if not (traffic or queries or pages):
        return {"empty": True, "note": "Bing has no data for this site yet (it needs a few days to weeks after adding the site)."}

    def table(rows: list, key: str) -> list[dict]:
        b, a = _by(_in(rows, before), key), _by(_in(rows, after), key)
        keys = sorted(set(b) | set(a), key=lambda k: -(a.get(k, {}).get("impressions", 0) + b.get(k, {}).get("impressions", 0)))
        return [{"key": k,
                 "clicks": [b.get(k, {}).get("clicks", 0), a.get(k, {}).get("clicks", 0)],
                 "impressions": [b.get(k, {}).get("impressions", 0), a.get(k, {}).get("impressions", 0)],
                 "position": [b.get(k, {}).get("position"), a.get(k, {}).get("position")]} for k in keys[:top]]

    # Daily traffic gives the most exact totals; fall back to summing the weekly page rows.
    src = traffic or pages
    return {
        "totals": {"before": _sum(_in(src, before)), "after": _sum(_in(src, after))},
        "queries": table(queries, "Query"),
        "pages": table(pages, "Query"),
        "note": "Bing's AI Performance (Copilot) report has no API: open Bing Webmaster Tools → AI Performance and paste the numbers.",
    }
