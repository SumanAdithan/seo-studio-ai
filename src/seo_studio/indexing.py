"""Is each page in Google? Uses Search Console URL Inspection (read-only: it cannot request indexing)."""
import xml.etree.ElementTree as ET

import requests

from . import site as s
from .google import Google, GoogleError

USER_AGENT = "SEO-Studio/0.1 (personal site check)"


def sitemap_urls(profile: s.Profile) -> list[str]:
    r = requests.get(f"{profile.domain}/sitemap.xml", headers={"User-Agent": USER_AGENT}, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    return [el.text.strip() for el in root.iter() if el.tag.endswith("loc") and el.text]


def check(g: Google, profile: s.Profile, urls: list[str] | None = None) -> dict:
    urls = urls or sitemap_urls(profile)
    results, not_indexed = [], []
    for url in urls[:100]:
        try:
            res = g.inspect(profile.search_console_property, url)
        except GoogleError as err:
            results.append({"url": s.page_path(profile, url), "error": str(err)})
            continue
        st = res.get("indexStatusResult", {})
        item = {
            "url": s.page_path(profile, url),
            "verdict": st.get("verdict"),
            "coverage": st.get("coverageState"),
            "last_crawl": (st.get("lastCrawlTime") or "never")[:10],
            "google_canonical": st.get("googleCanonical"),
            "fetch": st.get("pageFetchState"),
            "robots_txt": st.get("robotsTxtState"),
            "crawled_as": st.get("crawledAs"),
            "in_sitemap": bool(st.get("sitemap")),
        }
        rich = res.get("richResultsResult")
        if rich:
            item["rich_results"] = {
                "verdict": rich.get("verdict"),
                "found": [d.get("richResultType") for d in rich.get("detectedItems", [])],
                "problems": [i.get("issueMessage") for d in rich.get("detectedItems", [])
                             for it in d.get("items", []) for i in it.get("issues", [])][:5],
            }
        if st.get("userCanonical") and st.get("googleCanonical") and st["userCanonical"] != st["googleCanonical"]:
            item["canonical_mismatch"] = st["userCanonical"]
        results.append(item)
        if st.get("verdict") != "PASS":
            not_indexed.append(item)
    return {
        "checked": len(results),
        "indexed": sum(1 for r in results if r.get("verdict") == "PASS"),
        "not_indexed": not_indexed,
        "all": results,
        "next_step": "For each page not indexed: Search Console > URL Inspection > Test live URL > Request indexing (only a person can do this).",
    }
