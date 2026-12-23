"""Page speed and Core Web Vitals from Google's free PageSpeed Insights API (free key in secrets/pagespeed-api-key.txt).
Field data = real Chrome users over 28 days (only when the page has enough visitors); lab = one test load now."""
import requests

from .site import SECRETS

KEY_FILE = SECRETS / "pagespeed-api-key.txt"
API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
FIELD = {
    "LARGEST_CONTENTFUL_PAINT_MS": ("LCP (loading)", "ms"),
    "INTERACTION_TO_NEXT_PAINT": ("INP (response to taps)", "ms"),
    "CUMULATIVE_LAYOUT_SHIFT_SCORE": ("CLS (layout jumps)", "×100"),
}
LAB = {
    "largest-contentful-paint": "LCP",
    "cumulative-layout-shift": "CLS",
    "total-blocking-time": "TBT",
    "first-contentful-paint": "FCP",
    "speed-index": "Speed index",
}


def check(url: str, strategy: str = "mobile", api_key: str = "") -> dict:
    if not api_key and KEY_FILE.exists():
        api_key = KEY_FILE.read_text(encoding="utf-8").strip()
    params = [("url", url), ("strategy", strategy), ("category", "performance"), ("category", "seo")]
    if api_key:
        params.append(("key", api_key))
    r = requests.get(API, params=params, timeout=120)
    if r.status_code == 429:
        return {"url": url, "error": "PageSpeed limit reached. Without a key Google's shared limit is often used up: "
                "create a free API key (Google Cloud > APIs & Services > Credentials > Create API key, restricted to "
                "'PageSpeed Insights API', after enabling that API) and save it in secrets/pagespeed-api-key.txt."}
    if r.status_code >= 400:
        return {"url": url, "error": r.json().get("error", {}).get("message", r.text[:200])}
    data = r.json()
    lh = data.get("lighthouseResult", {})
    cats = lh.get("categories", {})
    out = {
        "url": url, "strategy": strategy,
        "performance_score": round((cats.get("performance", {}).get("score") or 0) * 100),
        "seo_score": round((cats.get("seo", {}).get("score") or 0) * 100),
        "lab": {name: lh.get("audits", {}).get(key, {}).get("displayValue") for key, name in LAB.items()},
    }
    exp = data.get("loadingExperience", {})
    if exp.get("metrics"):
        out["real_users"] = {
            "overall": exp.get("overall_category"),
            **{label: {"p75": m.get("percentile"), "unit": unit, "rating": m.get("category")}
               for key, (label, unit) in FIELD.items() if (m := exp["metrics"].get(key))},
        }
    else:
        out["real_users"] = "not enough Chrome visitors for real-user data yet; use the lab numbers"
    fails = [a.get("title") for a in lh.get("audits", {}).values()
             if a.get("score") is not None and a.get("score") < 0.5 and a.get("scoreDisplayMode") in ("binary", "numeric", "metricSavings")]
    out["biggest_problems"] = fails[:8]
    return out
