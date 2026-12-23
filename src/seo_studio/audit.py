"""Read one page (a URL, or an HTML file saved with Ctrl+S) and report what search engines see on it."""
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .indexing import USER_AGENT


def fetch(source: str) -> tuple[str, str]:
    """(html, url). A local file path is read as is; anything else is fetched with an honest user agent."""
    path = Path(source)
    if path.exists():
        return path.read_text(encoding="utf-8", errors="replace"), ""
    r = requests.get(source, headers={"User-Agent": USER_AGENT, "Accept-Language": "en;q=0.9"}, timeout=30)
    if r.status_code in (401, 403, 429) or "captcha" in r.text[:5000].lower():
        raise PermissionError(
            f"{source} refused the check ({r.status_code}). Open it in your browser, save it with Ctrl+S, "
            "and run audit_page with the saved file's path."
        )
    r.raise_for_status()
    if "charset" not in r.headers.get("content-type", "").lower():
        r.encoding = "utf-8"
    return r.text, r.url


def _text(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)) if el else ""


def _norm(text: str) -> str:
    """'20 KB' and '20kb' are the same search: join numbers to their units, lower-case, single spaces."""
    text = re.sub(r"(\d)\s+(kb|mb|px|cm|mm)\b", r"\1\2", text.lower())
    return re.sub(r"\s+", " ", text)


def _count(text: str, phrases: list[str]) -> int:
    """Non-overlapping matches of any phrase, longest first, so 'pan card scan' isn't counted again inside 'pan card scanner'."""
    phrases = sorted({_norm(p) for p in phrases if p}, key=len, reverse=True)
    if not phrases:
        return 0
    return len(re.findall("|".join(re.escape(p) for p in phrases), _norm(text)))


def _json_ld(soup) -> tuple[list[str], list[str]]:
    types, questions = [], []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for item in data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []:
            if not isinstance(item, dict):
                continue
            t = item.get("@type")
            types += t if isinstance(t, list) else [t] if t else []
            if t == "FAQPage":
                questions += [q.get("name", "") for q in item.get("mainEntity", []) if isinstance(q, dict)]
    return sorted(set(types)), questions


def audit(source: str, keyword: str = "", variants: list[str] | None = None) -> dict:
    html, url = fetch(source)
    soup = BeautifulSoup(html, "html.parser")
    types, faq_ld = _json_ld(soup)
    for tag in soup(["script", "style", "noscript", "template", "svg"]):
        tag.decompose()

    title = _text(soup.title)
    desc = (soup.find("meta", attrs={"name": "description"}) or {}).get("content", "")
    robots = (soup.find("meta", attrs={"name": "robots"}) or {}).get("content", "")
    canonical = (soup.find("link", rel="canonical") or {}).get("href", "")
    h1 = [_text(h) for h in soup.find_all("h1")]
    h2 = [_text(h) for h in soup.find_all("h2")]
    h3 = [_text(h) for h in soup.find_all("h3")]
    main = soup.find("main") or soup.body or soup
    body = _text(main)
    first_p = next((_text(p) for p in main.find_all("p") if len(_text(p)) > 40), "")
    faq_visible = [_text(s) for s in main.find_all("summary")] + [h for h in h3 if h.endswith("?")]
    faq = faq_ld or faq_visible

    host = urlparse(url).netloc if url else ""
    internal = external = 0
    for a in main.find_all("a", href=True):
        target = urlparse(urljoin(url or "https://x/", a["href"])).netloc
        if not url or target in ("", host, "x"):
            internal += 1
        else:
            external += 1
    images = main.find_all("img")

    report = {
        "source": url or source,
        "title": title, "title_length": len(title),
        "description": desc, "description_length": len(desc),
        "canonical": canonical, "robots": robots or "(none: index, follow)",
        "h1": h1, "h2": h2[:15], "h3_count": len(h3),
        "word_count": len(body.split()),
        "first_paragraph": first_p[:300],
        "faq_questions": faq[:15], "faq_count": len(faq),
        "structured_data": types,
        "links": {"internal": internal, "external": external},
        "images": {"total": len(images), "missing_alt": sum(1 for i in images if not i.get("alt"))},
        "warnings": [],
    }
    w = report["warnings"]
    if not 30 <= len(title) <= 65:
        w.append(f"Title is {len(title)} characters; Google shows about 50–60.")
    if not desc:
        w.append("No meta description.")
    if len(h1) != 1:
        w.append(f"{len(h1)} H1 headings; one is best.")
    if "noindex" in robots.lower():
        w.append("Page says noindex: Google will not list it.")

    if keyword:
        phrases = [keyword] + (variants or [])
        where = {
            "title": title, "description": desc, "h1": " ".join(h1), "h2": " ".join(h2),
            "first_paragraph": first_p, "faq": " ".join(faq), "url": url or source,
        }
        hits = {k: _count(v.replace("-", " ") if k == "url" else v, phrases) for k, v in where.items()}
        body_hits = _count(body, phrases)
        words = report["word_count"] or 1
        report["keyword"] = {
            "phrases": phrases, "in": hits, "body_count": body_hits,
            "density_pct": round(body_hits * len(keyword.split()) / words * 100, 2),
        }
        for place in ("title", "h1", "first_paragraph"):
            if not hits[place]:
                w.append(f"Keyword not in {place.replace('_', ' ')}.")
        if report["keyword"]["density_pct"] > 3:
            w.append("Keyword is repeated a lot (over 3% of words): may look like stuffing.")
    return report
