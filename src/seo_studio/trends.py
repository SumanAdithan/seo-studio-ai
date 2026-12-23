"""Google Trends interest (0–100, the site's country, last 12 months) for many keywords, 5 at a time, through a Trends provider (plug-in).
Batches share one anchor keyword, so all keywords end up on the same scale."""
import csv
import io
import json
import statistics

from . import providers


def _series_from_body(body: str, terms: list[str]) -> dict[str, list[float]]:
    data = json.loads(body[body.index("{"):])
    rows = data.get("default", {}).get("timelineData", [])
    out = {t: [] for t in terms}
    for row in rows:
        for t, v in zip(terms, row.get("value", [])):
            out[t].append(float(v))
    return out


def series_from_csv(text: str) -> dict[str, list[float]]:
    """A 'multiTimeline.csv' downloaded from Google Trends by hand (fallback)."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    start = next(i for i, ln in enumerate(lines) if ln.lower().startswith(("week", "month", "day")))
    reader = csv.reader(io.StringIO("\n".join(lines[start:])))
    header = next(reader)
    terms = [h.split(":")[0].strip() for h in header[1:]]
    out = {t: [] for t in terms}
    for row in reader:
        for t, v in zip(terms, row[1:]):
            out[t].append(float(v.replace("<1", "0.5") or 0))
    return out


def _summary(values: list[float]) -> dict:
    if not values:
        return {"average": 0, "direction": "no data"}
    k = max(1, len(values) // 4)
    first, last = statistics.mean(values[:k]), statistics.mean(values[-k:])
    direction = "rising" if last > first * 1.2 else "falling" if last < first * 0.8 else "steady"
    return {"average": round(statistics.mean(values), 1), "direction": direction}


def compare(keywords: list[str], anchor: str, country: str = "US") -> dict:
    """{keyword: {'average': on the anchor's scale, 'direction': rising/steady/falling}} through a Trends provider."""
    trends_providers = providers.registry().trends
    if not trends_providers:
        raise RuntimeError("No Google Trends provider is installed (plug-in); demand uses Bing numbers only.")
    others = [k for k in keywords if k != anchor]
    batches = [[anchor] + others[i:i + 4] for i in range(0, len(others), 4)] or [[anchor]]
    raw = trends_providers[0].interest(batches, country)
    result, base, failed = {}, None, []
    for item in raw:
        if not item.get("body"):
            failed += item["terms"]
            continue
        series = _series_from_body(item["body"], item["terms"])
        a = statistics.mean(series[anchor]) if series[anchor] else 0
        base = base or a
        scale = (base / a) if a else 1.0
        for term, values in series.items():
            if term in result and term == anchor:
                continue
            s = _summary(values)
            s["average"] = round(s["average"] * scale, 1)
            result[term] = s
    return {"by_keyword": result, "anchor": anchor, "not_loaded": failed,
            "note": "Relative interest: the anchor's average is the reference; 0 = too few searches."}


def from_inbox(folder, keywords: list[str]) -> dict:
    """Fallback without a Trends provider: 'multiTimeline.csv' files downloaded from trends.google.com
    (Explore → Interest over time → Download) into <site>/research/inbox/. Files are on their own scales:
    put one shared keyword in every comparison to keep them comparable."""
    wanted = {k.lower(): k for k in keywords}
    result, files = {}, []
    for f in sorted(folder.glob("*.csv")) if folder.exists() else []:
        try:
            series = series_from_csv(f.read_text(encoding="utf-8-sig"))
        except (StopIteration, ValueError):
            continue
        files.append(f.name)
        for term, values in series.items():
            key = wanted.get(term.lower())
            if key and key not in result:
                result[key] = _summary(values)
    return {"by_keyword": result, "anchor": None, "not_loaded": [k for k in keywords if k not in result],
            "note": f"From downloaded Trends files: {', '.join(files) or 'none'}; each file has its own 0–100 scale."}
