"""Market research: which tool to build next. For each candidate tool and its keywords:
demand (Bing searches + Google Trends when a Trends provider is installed), competition (who is on Google's page 1), and our own signal
(searches where Google already shows us). Ends in one ranked Markdown report; the final choice stays mine."""
from datetime import date
from pathlib import Path

from . import bing, serp, trends
from . import site as s
from .dates import compare_ranges
from .google import Google, GoogleError

# Sites with huge brands or budgets: hard to outrank for a broad keyword.
BIG = ("canva.com", "adobe.com", "picsart.com", "fotor.com", "pixlr.com", "photoroom.com", "remove.bg", "iloveimg.com",
       "ilovepdf.com", "smallpdf.com", "tinywow.com", "123apps.com", "freepik.com", "kapwing.com", "befunky.com",
       "qr-code-generator.com", "qrcode-monkey.com", "the-qrcode-generator.com", "microsoft.com", "google.com",
       "apple.com", "youtube.com", "wikipedia.org", "amazon.", "flipkart.com", "cutout.pro", "imgupscaler.ai")


def _is_big(domain: str) -> bool:
    return any(b in domain for b in BIG)


def _our_signal(g: Google | None, profile: s.Profile, keywords: list[str]) -> dict:
    """Impressions in the last 4 weeks for searches containing all words of any of the keywords."""
    if g is None:
        return {"impressions": None, "note": "Google not connected"}
    try:
        _, after = compare_ranges(28)
        rows = g.search(profile.search_console_property, after, ["query"], 5000)
    except GoogleError as err:
        return {"impressions": None, "note": str(err)}
    hits = {}
    for r in rows:
        q = r["keys"][0].lower()
        if any(all(w in q for w in kw.lower().split()) for kw in keywords):
            hits[r["keys"][0]] = int(r["impressions"])
    top = sorted(hits.items(), key=lambda x: -x[1])[:5]
    return {"impressions": sum(hits.values()), "searches": [f"{q} ({n})" for q, n in top]}


def _competition(found: dict, ours: str) -> dict:
    if "error" in found:
        return {"error": found["error"]}
    res = found["results"]
    big = [r["domain"] for r in res if _is_big(r["domain"])]
    small = [r["domain"] for r in res if r["kind"] == "site" and not _is_big(r["domain"]) and ours not in r["domain"]]
    level = "hard" if len(big) >= 5 else "medium" if len(big) >= 3 else "winnable"
    return {"level": level, "big_sites": big, "small_sites": small[:6],
            "we_are_there": next((r["position"] for r in res if ours in r["domain"]), None),
            "people_also_ask": found.get("people_also_ask", [])[:6]}


def run(profile: s.Profile, candidates: dict[str, list[str]], g: Google | None = None) -> dict:
    ours = profile.domain.split("//")[-1]
    all_kw = [k for kws in candidates.values() for k in kws]

    demand, errors = {}, {}
    for kw in all_kw:
        try:
            demand[kw] = bing.keyword(kw, profile.country.lower(), f"{profile.language}-{profile.country.upper()}")
        except bing.BingError as err:
            errors["bing"] = str(err)
            break

    anchor = max(all_kw, key=lambda k: demand.get(k, {}).get("per_month_broad", 0))
    try:
        tr = trends.compare(all_kw, anchor, profile.country)
    except Exception as err:  # noqa: BLE001 - Trends is optional; the rest still works
        inbox = s.folder(profile.id) / "research" / "inbox"
        tr = trends.from_inbox(inbox, all_kw)
        if not tr["by_keyword"]:
            errors["trends"] = (f"Google Trends not used ({err}). Optional: compare the keywords on trends.google.com, "
                                f"download the 'Interest over time' CSV into {inbox} and run again.")

    found = serp.lookup(profile.id, [kws[0] for kws in candidates.values()])

    tools = []
    for tool, kws in candidates.items():
        bing_sum = sum(demand.get(k, {}).get("per_month_broad", 0) for k in kws)
        trend_best = max((tr["by_keyword"].get(k, {}).get("average", 0) for k in kws), default=0)
        tools.append({
            "tool": tool, "keywords": kws,
            "bing_per_month": bing_sum,
            "trends_interest": trend_best,
            "trend_direction": next((tr["by_keyword"][k]["direction"] for k in kws if k in tr["by_keyword"]), "–"),
            "competition": _competition(found.get(kws[0], {"error": "no result"}), ours),
            "our_signal": _our_signal(g, profile, kws),
            "related": [r for k in kws for r in demand.get(k, {}).get("related", [])][:6],
            "per_keyword": {k: {"bing": demand.get(k, {}).get("per_month_broad"),
                                "trends": tr["by_keyword"].get(k, {}).get("average")} for k in kws},
        })

    max_bing = max((t["bing_per_month"] for t in tools), default=0) or 1
    max_tr = max((t["trends_interest"] for t in tools), default=0) or 1
    for t in tools:
        d = t["bing_per_month"] / max_bing * 100
        if tr["by_keyword"]:
            d = 0.6 * d + 0.4 * (t["trends_interest"] / max_tr * 100)
        level = t["competition"].get("level", "medium")
        chance = {"winnable": 1.0, "medium": 0.75, "hard": 0.45}[level]
        imp = t["our_signal"].get("impressions") or 0
        bonus = 20 if imp >= 20 else 10 if imp > 0 else 0
        t["demand_score"] = round(d)
        t["score"] = round(d * chance + bonus)
    tools.sort(key=lambda t: -t["score"])

    data = {"site": profile.id, "date": date.today().isoformat(), "tools": tools, "country": profile.country,
            "bing_months": next(iter(demand.values()), {}).get("months", ""), "trends_anchor": anchor, "errors": errors}
    data["report_file"] = str(save(profile, data))
    return data


def save(profile: s.Profile, d: dict) -> Path:
    lines = [f"# Which tool next? Market research {d['date']}", "",
             f"Demand: Bing searches per month in {d['country']} ({d['bing_months']}) and Google Trends interest "
             f"(last 12 months; reference keyword: '{d['trends_anchor']}'). Competition: Google page 1 today.",
             "Score = demand × chance to rank + a bonus when Google already shows us for it. It ranks options; it doesn't decide.", "",
             "| # | Tool | Score | Bing / month | Trends | Direction | Competition | Google already shows us |",
             "|---|---|---|---|---|---|---|---|"]
    for i, t in enumerate(d["tools"], 1):
        c, o = t["competition"], t["our_signal"]
        lines.append(f"| {i} | {t['tool']} | **{t['score']}** | {t['bing_per_month']:,} | {t['trends_interest']} | "
                     f"{t['trend_direction']} | {c.get('level', c.get('error', '?'))} | "
                     f"{o.get('impressions') if o.get('impressions') is not None else '–'} impressions |")
    lines.append("")
    for t in d["tools"]:
        c = t["competition"]
        lines += [f"## {t['tool']}", "",
                  "- Keywords: " + ", ".join(f"{k} (Bing {v['bing'] if v['bing'] is not None else '–'}, Trends {v['trends'] if v['trends'] is not None else '–'})"
                                             for k, v in t["per_keyword"].items())]
        if t["related"]:
            lines.append("- Related on Bing: " + ", ".join(f"{r['keyword']} ({r['per_month_broad']})" for r in t["related"]))
        if "level" in c:
            lines.append(f"- Page 1 big sites: {', '.join(c['big_sites']) or 'none'}; small sites: {', '.join(c['small_sites']) or 'none'}")
            if c["we_are_there"]:
                lines.append(f"- We are already on page 1, position {c['we_are_there']}")
            if c["people_also_ask"]:
                lines.append("- People also ask: " + " · ".join(c["people_also_ask"]))
        if t["our_signal"].get("searches"):
            lines.append("- Searches where Google shows us: " + ", ".join(t["our_signal"]["searches"]))
        lines.append("")
    for k, v in d["errors"].items():
        lines.append(f"- {k}: {v}")
    folder = s.folder(profile.id) / "research"
    folder.mkdir(exist_ok=True)
    f = folder / f"{d['date']}-tools.md"
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f
