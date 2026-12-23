"""Groundwork for a keyword group: who ranks, what their pages have that ours lacks, and what people ask.
Saves one Markdown plan per group; Claude writes the actual wording from it."""
import statistics
import tempfile
from datetime import date
from pathlib import Path

import requests

from . import audit as au
from . import serp
from . import site as s


def audit_any(url: str, keyword: str, variants: list[str]) -> dict:
    """Audit a page; if the site refuses a plain request, open it in my visible Chrome instead."""
    try:
        return au.audit(url, keyword, variants)
    except (PermissionError, requests.RequestException):
        try:
            html = serp.fetch_with_browser(url)
        except Exception as err:  # noqa: BLE001 - report, don't crash the whole groundwork
            return {"source": url, "error": f"Could not open ({err}). Save it with Ctrl+S and use audit_page on the file."}
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "page.html"
            f.write_text(html, encoding="utf-8")
            res = au.audit(str(f), keyword, variants)
        res["source"] = url
        res["opened_with"] = "chrome"
        return res


def _facts(a: dict) -> dict:
    k = a.get("keyword", {}).get("in", {})
    return {
        "source": a.get("source"), "title": a.get("title"), "h1": (a.get("h1") or [""])[0],
        "words": a.get("word_count", 0), "h2_count": len(a.get("h2", [])), "faq": a.get("faq_count", 0),
        "kw_title": k.get("title", 0), "kw_h1": k.get("h1", 0), "kw_first_p": k.get("first_paragraph", 0),
        "kw_faq": k.get("faq", 0), "kw_url": k.get("url", 0), "kw_body": a.get("keyword", {}).get("body_count", 0),
        "structured_data": a.get("structured_data", []), "h2": a.get("h2", []),
    }


def compare(profile: s.Profile, keyword: str, our_path: str, variants: list[str] | None = None, top: int = 4) -> dict:
    variants = variants or []
    found = serp.lookup(profile.id, [keyword])[keyword]
    if "error" in found:
        return {"keyword": keyword, "error": found["error"]}
    ours_host = profile.domain.split("//")[-1]
    our_rank = next((r["position"] for r in found["results"] if ours_host in r["domain"]), None)
    rivals = [r for r in found["results"] if r["kind"] == "site" and ours_host not in r["domain"]][:top]
    ours = _facts(au.audit(profile.domain + our_path, keyword, variants))
    theirs = [dict(_facts(audit_any(r["url"], keyword, variants)), position=r["position"]) for r in rivals]
    theirs = [t for t in theirs if not any(d in (t.get("title") or "").lower() for d in ("404", "not found", "does not exist", "403 forbidden"))]
    dead = ("404", "not found", "does not exist", "403 forbidden")
    ok = [t for t in theirs if t.get("words", 0) >= 100 and not any(d in (t.get("title") or "").lower() for d in dead)]
    gaps = []
    if ok:
        med = lambda k: statistics.median(t[k] for t in ok)  # noqa: E731
        if ours["words"] < med("words") * 0.6:
            gaps.append(f"Our page has {ours['words']} words; the ranking pages have about {med('words'):.0f} (median).")
        if ours["h2_count"] <= med("h2_count") - 2:
            gaps.append(f"{ours['h2_count']} section headings vs about {med('h2_count'):.0f}.")
        if ours["faq"] <= med("faq") - 2:
            gaps.append(f"{ours['faq']} FAQ questions vs about {med('faq'):.0f}.")
        for key, label in (("kw_h1", "main heading (H1)"), ("kw_first_p", "first paragraph"), ("kw_faq", "FAQ"), ("kw_url", "URL")):
            share = sum(1 for t in ok if t[key]) / len(ok)
            if not ours[key] and share >= 0.5:
                gaps.append(f"'{keyword}' is in the {label} of {share:.0%} of ranking pages, not in ours.")
    return {
        "keyword": keyword, "our_position_in_this_search": our_rank, "results": found["results"],
        "people_also_ask": found["people_also_ask"], "related_searches": found["related_searches"],
        "ours": ours, "competitors": theirs, "gaps": gaps,
    }


def run(profile: s.Profile, group: str, our_path: str, keywords: list[str] | None = None) -> dict:
    keywords = keywords or profile.keyword_groups.get(group, [])[:3]
    if not keywords:
        raise ValueError(f"No keywords for group '{group}' in the profile")
    found = serp.lookup(profile.id, keywords)  # one browser session for all of them
    main = compare(profile, keywords[0], our_path, keywords[1:])
    questions, related = [], []
    for kw in keywords:
        for q in found.get(kw, {}).get("people_also_ask", []):
            if q.endswith("?") and q not in questions:
                questions.append(q)
        for r in found.get(kw, {}).get("related_searches", []):
            if not r.isdigit() and r not in related:
                related.append(r)
    data = {"group": group, "page": our_path, "keywords": keywords, "main": main,
            "people_also_ask": questions, "related_searches": related,
            "errors": {kw: v["error"] for kw, v in found.items() if "error" in v}}
    data["plan_file"] = str(save(profile, data))
    return data


def save(profile: s.Profile, d: dict) -> Path:
    m = d["main"]
    lines = [f"# Groundwork: {d['group']} → {d['page']} ({date.today():%Y-%m-%d})", "",
             f"Keywords: {', '.join(d['keywords'])}", ""]
    if "error" in m:
        lines += [f"Main keyword failed: {m['error']}", ""]
    else:
        lines += [f"## Google results for '{m['keyword']}' ({profile.country})", "",
                  f"Our position in this search: {m['our_position_in_this_search'] or 'not in the top 10'}", "",
                  "| # | Site | Title | Kind |", "|---|---|---|---|"]
        lines += [f"| {r['position']} | {r['domain']} | {r['title']} | {r['kind']} |" for r in m["results"]] + [""]
        lines += ["## Our page vs the ranking pages", "",
                  "| Page | Words | Sections | FAQ | Keyword in title / H1 / 1st para / FAQ / URL | Keyword count |",
                  "|---|---|---|---|---|---|"]
        for f in [m["ours"]] + m["competitors"]:
            tag = "**ours**" if f is m["ours"] else f"#{f.get('position')} {f.get('source')}"
            lines.append(f"| {tag} | {f['words']} | {f['h2_count']} | {f['faq']} | "
                         f"{f['kw_title']} / {f['kw_h1']} / {f['kw_first_p']} / {f['kw_faq']} / {f['kw_url']} | {f['kw_body']} |")
        lines += ["", "## Gaps", ""] + [f"- {g}" for g in m["gaps"] or ["No big structural gaps."]] + [""]
        lines += ["## Section ideas (their headings)", ""]
        for f in m["competitors"]:
            if f.get("h2"):
                lines.append(f"- {f['source']}: " + " · ".join(f["h2"][:12]))
        lines.append("")
    if d["people_also_ask"]:
        lines += ["## People also ask (FAQ ideas)", ""] + [f"- {q}" for q in d["people_also_ask"]] + [""]
    if d["related_searches"]:
        lines += ["## Related searches", ""] + [f"- {r}" for r in d["related_searches"]] + [""]
    for kw, err in d["errors"].items():
        lines.append(f"- '{kw}' not looked up: {err}")
    folder = s.folder(profile.id) / "groundwork"
    folder.mkdir(exist_ok=True)
    f = folder / f"{date.today():%Y-%m-%d}-{d['group']}.md"
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f
