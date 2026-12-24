"""Google results for a keyword, from a results page saved with Ctrl+S or from a search provider
(an API with your own key, or a plug-in). Cached per keyword and month, so a keyword is never fetched twice in a month."""
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup

from . import db, providers
from . import site as s
# Results we can't compete with or learn from as a tool page: app stores, video, social, government.
SKIP = ("play.google.com", "apps.apple.com", "youtube.com", "facebook.com", "instagram.com", "x.com",
        "twitter.com", "linkedin.com", ".gov.in", ".nic.in", "wikipedia.org", "google.com")
FORUMS = ("reddit.com", "quora.com")


def slug(keyword: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", keyword.lower()).strip("-")


def folder(site: str, month: str | None = None) -> Path:
    path = s.folder(site) / "serp" / (month or date.today().strftime("%Y-%m"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def inbox(site: str) -> Path:
    path = s.folder(site) / "serp" / "inbox"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _clean_href(href: str, links: dict, cite: str) -> str:
    if href.startswith("/url?"):
        return parse_qs(urlparse(href).query).get("q", [href])[0]
    if href.startswith("/goto"):
        if href in links:
            return links[href]
        # Fallback: rebuild from the address Google shows, e.g. "https://site.com › pan-card-scanner"
        parts = [p.strip() for p in cite.split("›")]
        if parts and parts[0].startswith("http") and not any(p in ("...", "…") or p.endswith(("...", "…")) for p in parts):
            return "/".join([parts[0].rstrip("/")] + parts[1:])
        return parts[0] if parts and parts[0].startswith("http") else ""
    return href


def kind_of(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if any(x in host for x in FORUMS):
        return "forum"
    if any(host.endswith(x) or x in host for x in SKIP):
        return "skip"
    return "site"


def parse(html: str, links: dict | None = None) -> dict:
    """Top results, 'People also ask' and related searches from a Google results page."""
    soup = BeautifulSoup(html, "html.parser")
    area = soup.select_one("#rso") or soup.select_one("#search") or soup
    results, seen = [], set()
    for h3 in area.select("h3"):
        a = h3.find_parent("a")
        if not a or not a.get("href"):
            continue
        cite = a.find("cite")
        url = _clean_href(a["href"], links or {}, cite.get_text(" ", strip=True) if cite else "")
        if not url.startswith("http") or url in seen:
            continue
        seen.add(url)
        block = a.find_parent("div", attrs={"data-hveid": True}) or a.parent
        snippet = ""
        if block:
            snip = block.select_one("div.VwiC3b, div[data-sncf], span.aCOpRe")
            snippet = snip.get_text(" ", strip=True) if snip else ""
        results.append({"position": len(results) + 1, "title": h3.get_text(" ", strip=True), "url": url,
                        "domain": urlparse(url).netloc.removeprefix("www."), "kind": kind_of(url), "snippet": snippet[:240]})
    questions = []
    for el in soup.select("[data-q]"):
        q = el.get("data-q", "").strip()
        if q.endswith("?") and len(q.split()) >= 3 and q not in questions:
            questions.append(q)
    if not questions:
        for el in soup.select("div.related-question-pair"):
            q = el.get_text(" ", strip=True)
            if q.endswith("?") and q not in questions:
                questions.append(q)
    related = []
    for a in soup.select("#botstuff a[href^='/search'], #bres a[href^='/search']"):
        t = a.get_text(" ", strip=True)
        if t and len(t) < 80 and not t.isdigit() and t not in related and not t.lower().startswith(("next", "more results")):
            related.append(t)
    return {"results": results[:10], "people_also_ask": questions[:10], "related_searches": related[:10]}


def cached(site: str, keyword: str) -> dict | None:
    month = date.today().strftime("%Y-%m")
    hit = db.one("SELECT data FROM serp WHERE site = ? AND keyword = ? AND month = ?", (site, keyword.lower(), month))
    if hit:
        return json.loads(hit["data"])
    f = folder(site) / f"{slug(keyword)}.json"  # cache file from before the database
    if f.exists():
        data = json.loads(f.read_text(encoding="utf-8"))
        _store(site, keyword, data)
        return data
    return None


def _store(site: str, keyword: str, data: dict) -> None:
    db.execute("INSERT OR REPLACE INTO serp (site, keyword, month, fetched, source, data) VALUES (?, ?, ?, ?, ?, ?)",
               (site, keyword.lower(), date.today().strftime("%Y-%m"), db.now(), data.get("source", ""),
                json.dumps(data, ensure_ascii=False)))


def _save(site: str, keyword: str, data: dict, how: str) -> dict:
    data = {"keyword": keyword, "date": date.today().isoformat(), "source": how, **data}
    _store(site, keyword, data)
    return data


def from_inbox(site: str, keyword: str) -> dict | None:
    """A results page I saved myself: sites/<id>/serp/inbox/<keyword-slug>.html (or any name containing it)."""
    for f in inbox(site).glob("*.htm*"):
        if slug(keyword) in slug(f.stem):
            data = _save(site, keyword, parse(f.read_text(encoding="utf-8", errors="replace")), f"saved page {f.name}")
            f.rename(f.with_suffix(f.suffix + ".done"))
            return data
    return None


def _finish(raw: dict) -> dict:
    """Provider answers are either a raw results page (parse it) or ready-made results (add domain and kind)."""
    if "html" in raw:
        return parse(raw["html"], raw.get("links"))
    results = []
    for r in raw.get("results", [])[:10]:
        url = r.get("url", "")
        results.append({"position": r.get("position", len(results) + 1), "title": r.get("title", ""), "url": url,
                        "domain": urlparse(url).netloc.removeprefix("www."), "kind": kind_of(url),
                        "snippet": r.get("snippet", "")})
    return {"results": results, "people_also_ask": raw.get("people_also_ask", [])[:10],
            "related_searches": raw.get("related_searches", [])[:10]}


def lookup(site: str, keywords: list[str], refresh: bool = False) -> dict:
    profile = s.load(site)
    out, todo = {}, []
    for kw in keywords:
        hit = None if refresh else (cached(site, kw) or from_inbox(site, kw))
        if hit:
            out[kw] = hit
        else:
            todo.append(kw)
    for provider in providers.registry().search:
        if not todo:
            break
        try:
            got = provider.search(todo, profile.country, profile.language)
        except Exception as err:  # noqa: BLE001 - try the next provider
            got = {kw: {"error": f"{provider.name}: {err}"} for kw in todo}
        still = []
        for kw in todo:
            raw = got.get(kw, {"error": "no result"})
            parsed = _finish(raw) if "error" not in raw else None
            if parsed and parsed["results"]:
                out[kw] = _save(site, kw, parsed, provider.name)
            else:
                out[kw] = {"error": raw.get("error") or f"{provider.name} returned no results for '{kw}'"}
                still.append(kw)
        todo = still
    for kw in todo:
        if kw not in out:
            out[kw] = {"error": "No search provider is set up."}
        out[kw]["error"] += (f" Fallback: search '{kw}' on Google yourself, save the results page with Ctrl+S "
                             f"as {inbox(site) / (slug(kw) + '.html')}, and run again.")
    return out


def fetch_with_browser(url: str) -> str:
    """A page that refused a plain request, through a page provider (plug-in), if one is installed."""
    for provider in providers.registry().page:
        return provider.fetch(url)
    raise RuntimeError("No page provider is installed: open the page in your browser, save it with Ctrl+S, "
                       "and run audit_page on the saved file.")
