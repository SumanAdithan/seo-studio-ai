"""Make an EXAMPLE data folder (made-up numbers for a made-up site) to try the desktop app or take screenshots.

    python examples/make_demo_data.py <folder>
    then point the app at it: Settings → Data folder → Change (or the welcome screen: "I already have a data folder")

Nothing here is real: the site is example.com and every number is generated."""
import math
import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path

folder = Path(sys.argv[1] if len(sys.argv) > 1 else "demo-data").resolve()
os.environ["SEO_STUDIO_HOME"] = str(folder)  # before importing the engine

from seo_studio import db, memory  # noqa: E402
from seo_studio import site as s  # noqa: E402

rnd = random.Random(7)
END = date(2026, 12, 21)
SITE = "example"

s.save(s.Profile(
    id=SITE, name="Example Tools", domain="https://example.com", search_console_property="sc-domain:example.com",
    country="US", language="en",
    keyword_groups={"compress": ["image compressor", "compress image"], "resize": ["image resizer", "resize image"]},
    group_pages={"compress": "/image-compressor", "resize": "/image-resizer"},
))

# 16 months of daily Search Console totals: slow start, a bump after each change, steady growth
days, start = [], END - timedelta(days=480)
for i in range((END - start).days + 1):
    d = start + timedelta(days=i)
    trend = 8 + 70 * (i / 480) ** 1.6 + (12 if d >= date(2026, 10, 12) else 0) + (18 if d >= date(2026, 11, 20) else 0)
    weekly = 1 + 0.18 * math.sin(i / 7 * 2 * math.pi)
    impressions = max(5, int(trend * 22 * weekly * rnd.uniform(0.85, 1.15)))
    clicks = max(0, int(impressions * rnd.uniform(0.035, 0.055)))
    days.append({"date": d.isoformat(), "clicks": clicks, "impressions": impressions,
                 "ctr": clicks / impressions, "position": round(rnd.uniform(9, 13) - i / 120, 1)})
db.save_daily(SITE, days)

for day, page, what, kw in [
    ("2026-10-12", "/image-compressor", 'Title "Image Compressor – JPG, PNG & WebP, Free"; keyword in the first paragraph', "image compressor"),
    ("2026-10-12", "/image-resizer", "New section: resize to exact pixels, +2 FAQ questions", "image resizer"),
    ("2026-11-20", "/", "New home page headline and a clearer list of tools", ""),
    ("2026-11-20", "/compress-to-100kb", "New landing page: compress an image to 100 KB", "compress image to 100kb"),
    ("2026-12-15", "/image-cropper", 'H1 "Crop image online"; +3 sections; 210 → 420 words', "crop image"),
]:
    memory.log_change(SITE, page, what, kw, day)
# "Measure results" for the older changes (clicks a day, 4 weeks before vs after)
measured = {"/image-compressor": (7.4, 12.2, 4.1, 5.6, 9.1, 7.4), "/image-resizer": (5.6, 7.3, 4.4, 4.8, 10.2, 9.0),
            "/": (4.2, 3.6, 5.0, 4.3, 6.0, 6.4), "/compress-to-100kb": (0.0, 2.3, 0.0, 3.4, 30.0, 12.1)}
items = []
for c in memory.load(SITE)["changes"]:
    m = measured.get(c["page"])
    if m:
        items.append({**c, "before": {"clicks_per_day": m[0], "impressions_per_day": 0, "ctr_pct": m[2], "position": m[4]},
                      "after": {"clicks_per_day": m[1], "impressions_per_day": 0, "ctr_pct": m[3], "position": m[5]}, "after_days": 28})
    else:
        items.append({**c, "result": "too early: under 7 days of data since the change"})
db.save_run(SITE, "results", {}, items)
memory.add_lesson(SITE, "Exact search words at the start of the title worked: /image-compressor clicks doubled in 4 weeks.")


def total(rows):
    c, i = sum(r["clicks"] for r in rows), sum(r["impressions"] for r in rows)
    return c, i, round(c / i * 100, 2), round(sum(r["position"] for r in rows) / len(rows), 1)


before, after = total(days[-56:-28]), total(days[-28:])
pct = lambda b, a: f"{'+' if a >= b else ''}{round((a - b) / b * 100)}%"  # noqa: E731


def row(key, cb, ca, ib, ia, pb, pa):
    return {"key": key, "clicks": [cb, ca], "impressions": [ib, ia], "ctr_pct": [round(cb / ib * 100, 1), round(ca / ia * 100, 1)], "position": [pb, pa]}


result = {
    "site": SITE, "before": "Oct 27 – Nov 23, 2026", "after": "Nov 24 – Dec 21, 2026", "days": 28,
    "search_console": {
        "totals": {"clicks": [before[0], after[0], pct(before[0], after[0])], "impressions": [before[1], after[1], pct(before[1], after[1])],
                   "ctr_pct": [before[2], after[2]], "position": [before[3], after[3]]},
        "pages": [row("/image-compressor", 210, 342, 4100, 6020, 9.1, 7.4), row("/image-resizer", 160, 205, 3500, 4300, 10.2, 9.0),
                  row("/", 120, 101, 2400, 2350, 6.0, 6.4), row("/compress-to-100kb", 0, 64, 10, 1900, 30.0, 12.1),
                  row("/image-cropper", 70, 52, 1800, 1700, 11.5, 12.8), row("/image-converter", 40, 44, 1200, 1300, 14.0, 13.6)],
        "top_queries": [row("image compressor", 90, 150, 1500, 2300, 8.0, 6.1), row("compress image to 100kb", 0, 40, 5, 900, 28.0, 11.0),
                        row("resize image", 60, 75, 1400, 1600, 10.0, 9.2), row("crop image online", 30, 21, 700, 650, 11.0, 12.6)],
    },
    "bing": {"totals": {"before": {"clicks": 0, "impressions": 0}, "after": {"clicks": 0, "impressions": 0}}, "note": "Example data: no Bing numbers."},
}
reports = folder / "sites" / SITE / "reports"
reports.mkdir(parents=True, exist_ok=True)
(reports / "2026-12-22.md").write_text("# Monthly report (example data)\n\nMade-up numbers for example.com.\n", encoding="utf-8")
db.save_run(SITE, "monthly", {"days": 28}, result, str(reports / "2026-12-22.md"))
print(f"Example data written to {folder}")
