"""MCP server. A thin layer over the seo_studio modules; it holds no logic of its own."""
import functools
import inspect
from datetime import date
from typing import Any

from mcp.server.mcpserver import MCPServer

from seo_studio import audit as au
from seo_studio import bing, db, providers
from seo_studio import groundwork as gw
from seo_studio import indexing, memory, opportunities, report, research, serp, speed
from seo_studio import site as s
from seo_studio.google import Google, GoogleError
from seo_studio.paths import HOME

mcp = MCPServer("seo-studio", instructions="""You help the owner improve Google search results for their own small websites. They are not an SEO expert: explain in plain, short words.

MONTHLY CHECK
1. get_site, then monthly_report. It saves a Markdown report in the site's reports folder; give the owner that path.
2. find_opportunities and results_of_change. Compare with the site's memory and lessons before suggesting anything.
3. check_indexing for the sitemap. For pages not indexed, tell the owner to use URL Inspection > Request indexing: only a person can do that.
   Mention rich-result problems (FAQ snippets) it finds.
   Once in a while (or after a big change), page_speed on the main pages: on phones, LCP under 2.5 s, INP under 200 ms and CLS under 0.1 are "good".
4. Summarise: what improved, what got worse, and at most 3–5 changes, most valuable first. Wait for the owner's OK.

GROUNDWORK FOR A KEYWORD GROUP
1. groundwork(site, group): it gets Google results through the installed search provider, reads the top tool sites, compares them with our page and saves a plan file.
   check_setup lists the providers. If a plug-in opens a browser window, tell the owner first and that they may need to solve a check in it.
2. From the plan, propose concrete wording: title, H1, first paragraph, sections worth adding, FAQ questions from "People also ask". Never copy competitor text; write our own, true to what our tool does.
3. With no provider (or when one fails), the fallback is: the owner searches Google and saves the results page with Ctrl+S into the inbox folder the tool names; run again.
audit_page and serp_lookup can also be used alone.

WHICH TOOL TO BUILD NEXT
market_research with candidate tools and 1–3 keywords each (the words people in the site's country would type).
It uses Bing numbers, Google Trends when a Trends provider is installed, and Google results. Then explain the ranking in plain words, add what the numbers can't see
(works fully on the device? licence? build effort? fits the site?) and recommend an order. The owner decides.

RULES
- Read-only: these tools never change a site or Google. Suggest changes; the owner approves; edits happen in the site's own repo.
- After the owner makes a change, log_change it, with the exact page path and the keyword.
- Do not suggest changing a page again within 4 weeks of its last change (find_opportunities marks these): Google needs time to react.
- Natural wording only: the keyword once in the title, the H1, the first paragraph and one FAQ question. Never stuff keywords.
- Never invent numbers. Small numbers move a lot month to month: say when a change is too small to trust.
- Visitors from the owner's own city are left out of GA4 numbers (exclude_cities).
- When a result teaches something that will matter again, save it with add_lesson and tell the owner in one line.
""")

_google: Google | None = None


def g() -> Google:
    global _google
    if _google is None:
        _google = Google()
    return _google


def recorded(kind: str):
    """Save each tool run (its inputs and result) in the database, so the desktop app can show the history.
    Recording never breaks a tool: if saving fails, the result is still returned."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            result = fn(*args, **kwargs)
            try:
                bound = inspect.signature(fn).bind(*args, **kwargs)
                bound.apply_defaults()
                params = dict(bound.arguments)
                file_path = (result.get("report_file") or result.get("plan_file") or "") if isinstance(result, dict) else ""
                db.save_run(params.get("site"), kind, params, result if isinstance(result, dict) else {"items": result}, file_path)
            except Exception:  # noqa: BLE001
                pass
            return result
        return inner
    return wrap


def _guard(fn):
    try:
        return fn()
    except GoogleError as err:
        return {"error": str(err)}


@mcp.tool()
def get_site(site: str | None = None) -> dict[str, Any]:
    """List the sites, or show one site's profile, lessons and logged changes."""
    if site is None and len(s.names()) != 1:
        return {"sites": s.names()}
    site = site or s.names()[0]
    mem = memory.load(site)
    return {"profile": s.load(site).model_dump(), "lessons": mem["lessons"], "changes": mem["changes"],
            "reports_folder": str(s.folder(site) / "reports")}


@mcp.tool()
def check_setup() -> dict[str, Any]:
    """What is connected: Google (Search Console, GA4), Bing, PageSpeed, providers, plug-ins and the data folder.
    Each part is checked on its own, so one missing piece never hides the others."""
    reg = providers.registry()
    out: dict[str, Any] = {
        "data_folder": str(HOME),
        "sites": {name: {} for name in s.names()},
        "pagespeed_key": speed.KEY_FILE.exists(),
        "providers": {"search": [p.name for p in reg.search] + ["saved pages (always)"],
                      "trends": [p.name for p in reg.trends], "page": [p.name for p in reg.page],
                      "plugins": reg.loaded, "plugin_errors": reg.errors},
    }
    try:
        props = [x["siteUrl"] for x in g().sites()]
        out["google"] = {"signed_in_as": g().email, "search_console_properties": props}
        for name in s.names():
            p = s.load(name)
            ok_ga = None
            if p.ga4_property_id:
                try:
                    _, after = report.compare_ranges(7)
                    g().ga4(p.ga4_property_id, [("after", after)], [], ["sessions"], [], limit=1)
                    ok_ga = True
                except GoogleError as err:
                    ok_ga = str(err)
            out["sites"][name] = {"search_console": p.search_console_property in props, "ga4": ok_ga}
    except GoogleError as err:
        out["google"] = {"connected": False, "next_step": str(err)}
    try:
        bing_sites = bing._get("GetUserSites") or []
        out["bing"] = {"key": True, "sites": [x.get("Url") for x in bing_sites if x.get("IsVerified")]}
    except bing.BingError as err:
        out["bing"] = {"key": False, "note": str(err)}
    if not s.names():
        out["next_step_site"] = "Add a site: copy examples/site-profile.example.json to sites/<id>/profile.json in the data folder."
    return out


@mcp.tool()
@recorded("monthly")
def monthly_report(site: str, days: int = 28, end: str | None = None) -> dict[str, Any]:
    """Compare the last `days` (default 4 weeks, ending 3 days ago) with the same length before: Search Console + GA4. Saves a Markdown report."""
    return _guard(lambda: report.build(g(), s.load(site), days, date.fromisoformat(end) if end else None))


@mcp.tool()
@recorded("opportunities")
def find_opportunities(site: str, days: int = 28, min_impressions: int = 15) -> dict[str, Any]:
    """Easiest wins: searches on page 2, low click rates, new searches, pages that dropped."""
    return _guard(lambda: opportunities.find(g(), s.load(site), days, min_impressions=min_impressions))


@mcp.tool()
@recorded("indexing")
def check_indexing(site: str, urls: list[str] | None = None) -> dict[str, Any]:
    """Is each page in Google? Default: every URL in the site's sitemap (up to 100)."""
    return _guard(lambda: indexing.check(g(), s.load(site), urls))


@mcp.tool()
@recorded("audit")
def audit_page(source: str, keyword: str = "", variants: list[str] | None = None) -> dict[str, Any]:
    """What a page shows search engines: title, headings, words, keyword placement, FAQ, structured data. `source` is a URL or a saved .html file."""
    try:
        return au.audit(source, keyword, variants)
    except PermissionError as err:
        return {"error": str(err)}


@mcp.tool()
@recorded("speed")
def page_speed(site: str | None = None, paths: list[str] | None = None, strategy: str = "mobile") -> list[dict[str, Any]]:
    """Speed and Core Web Vitals (LCP, INP, CLS) from Google PageSpeed Insights, real-user data when Google has it.
    paths: full URLs (no site needed) or paths on the site; default: the site's main pages (up to 6). ~20–40 s per page."""
    if site is None:
        urls = [x for x in (paths or []) if x.startswith("http")]
        if not urls:
            return [{"error": "Give full URLs in paths, or a site from the profiles."}]
        return [speed.check(u, strategy) for u in urls]
    p = s.load(site)
    paths = paths or list(p.page_files)[:6]
    return [speed.check(x if x.startswith("http") else p.domain + x, strategy) for x in paths]


@mcp.tool()
def serp_lookup(site: str, keywords: list[str], refresh: bool = False) -> dict[str, Any]:
    """Google results (in the site's country) for keywords: top 10, People also ask, related searches. Reads pages saved in
    the site's serp/inbox folder and this month's cache first, then asks the installed search providers."""
    found = serp.lookup(site, keywords, refresh)
    return {kw: ({k: v for k, v in d.items() if k != "snippet"} if "error" in d else
                 {"results": [{k: r[k] for k in ("position", "domain", "title", "kind", "url")} for r in d["results"]],
                  "people_also_ask": d["people_also_ask"], "related_searches": d["related_searches"], "date": d["date"]})
            for kw, d in found.items()}


@mcp.tool()
@recorded("groundwork")
def groundwork(site: str, group: str, keywords: list[str] | None = None, page: str | None = None) -> dict[str, Any]:
    """Full groundwork for a keyword group from the profile (e.g. 'pan'): Google results, top competitor pages vs ours,
    gaps, People-also-ask questions. Saves a Markdown plan in the site's groundwork folder."""
    p = s.load(site)
    our = page or p.group_pages.get(group)
    if not our:
        return {"error": f"No page for group '{group}': pass page='/path' or add it to group_pages in the profile."}
    d = gw.run(p, group, our, keywords)
    m = d["main"]
    if "error" not in m:
        m = {k: m[k] for k in ("keyword", "our_position_in_this_search", "gaps", "ours")} | {
            "competitors": [{k: c.get(k) for k in ("position", "source", "title", "h1", "words", "h2_count", "faq",
                                                   "kw_h1", "kw_first_p", "h2")} for c in m["competitors"]]}
    return {"plan_file": d["plan_file"], "main": m, "people_also_ask": d["people_also_ask"],
            "related_searches": d["related_searches"], "errors": d["errors"]}


@mcp.tool()
@recorded("research")
def market_research(site: str, candidates: dict[str, list[str]]) -> dict[str, Any]:
    """Rank candidate tools: Bing searches per month (site's country), Google Trends interest, Google page-1 competition, and
    searches where Google already shows us. candidates: {"QR code generator": ["qr code generator", "upi qr code"], ...}"""
    p = s.load(site)
    try:
        google = g()
    except GoogleError:
        google = None
    d = research.run(p, candidates, google)
    return {"report_file": d["report_file"], "errors": d["errors"], "ranking": [
        {k: t[k] for k in ("tool", "score", "demand_score", "bing_per_month", "trends_interest", "trend_direction")}
        | {"competition": t["competition"].get("level", t["competition"].get("error")),
           "big_sites": t["competition"].get("big_sites"), "our_impressions": t["our_signal"].get("impressions")}
        for t in d["tools"]]}


@mcp.tool()
def log_change(site: str, page: str, what: str, keyword: str = "", day: str | None = None) -> dict[str, Any]:
    """Remember a change made to a page (path like /pan-card-scan), so its effect can be measured later. day: YYYY-MM-DD, default today."""
    return memory.log_change(site, page, what, keyword, day)


@mcp.tool()
@recorded("results")
def results_of_change(site: str) -> list[dict[str, Any]] | dict[str, Any]:
    """For every logged change: that page's clicks, impressions, click rate and position per day, before vs after."""
    return _guard(lambda: memory.results(g(), s.load(site)))


@mcp.tool()
def add_lesson(site: str, lesson: str) -> list[str]:
    """Save a short lesson learned on this site, e.g. 'Titles starting with the exact search words doubled clicks'."""
    return memory.add_lesson(site, lesson)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
