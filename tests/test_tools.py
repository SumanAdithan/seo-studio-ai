from datetime import date
from pathlib import Path

import pytest
from conftest import FakeGoogle, row

from seo_studio import audit, memory, opportunities, report
from seo_studio.dates import around, compare_ranges

TODAY = date(2026, 12, 20)


def test_ranges_end_three_days_ago_and_match_in_length():
    before, after = compare_ranges(28, today=TODAY)
    assert (after.start, after.end) == (date(2026, 11, 20), date(2026, 12, 17))
    assert (before.start, before.end) == (date(2026, 10, 23), date(2026, 11, 19))
    assert before.days == after.days == 28
    with pytest.raises(ValueError):
        compare_ranges(28, end=date(2026, 12, 19), today=TODAY)


def test_around_a_change_is_too_early_in_the_first_week():
    _, after = around(date(2026, 12, 12), today=TODAY)
    assert after is None
    before, after = around(date(2026, 11, 18), today=TODAY)
    assert before.end == date(2026, 11, 17) and after.start == date(2026, 11, 19)
    assert after.end == date(2026, 12, 16)


def _fake(boundary=date(2026, 11, 20)):
    return FakeGoogle({
        "before": {
            (): [row(None, 39, 1065, 10.2)],
            ("query",): [row("pan card scanner", 0, 53, 8.4), row("local image", 2, 106, 6.6)],
            ("page",): [row("https://demo.test/pan-card-scan", 7, 260, 8.7), row("https://demo.test/image-resizer", 7, 116, 6.6)],
            ("country",): [], ("device",): [],
        },
        "after": {
            (): [row(None, 79, 2320, 10.1)],
            ("query",): [row("pan card scanner", 6, 155, 8.9), row("local image", 1, 91, 10.9),
                         row("scanned copy of aadhar card", 0, 27, 6.9), row("improve this image", 0, 22, 7.0)],
            ("query", "page"): [row("pan card scanner", 6, 155, 8.9, "https://demo.test/pan-card-scan"),
                                row("scanned copy of aadhar card", 0, 27, 6.9, "https://demo.test/aadhaar-card-scan"),
                                row("improve this image", 0, 22, 7.0, "https://demo.test/image-enhancer")],
            ("page",): [row("https://demo.test/pan-card-scan", 38, 688, 7.5), row("https://demo.test/image-resizer", 3, 135, 16.5)],
            ("country",): [], ("device",): [],
        },
        "ga4": {("sessionDefaultChannelGroup",): [
            {"range": "before", "dims": ["Organic Search"], "metrics": {"sessions": 48, "engagedSessions": 33, "keyEvents": 0}},
            {"range": "after", "dims": ["Organic Search"], "metrics": {"sessions": 92, "engagedSessions": 72, "keyEvents": 81}},
        ]},
    }, boundary)


def test_monthly_report_totals_pages_and_saved_markdown(site_dir, monkeypatch):
    monkeypatch.setattr(report, "compare_ranges", lambda days, end=None: compare_ranges(days, end, today=TODAY))
    g = _fake()
    site_dir.brand_terms = ["local image"]
    data = report.build(g, site_dir)
    sc = data["search_console"]
    assert sc["totals"]["clicks"] == [39, 79, "+103%"]
    assert sc["pages"][0]["key"] == "/pan-card-scan" and sc["pages"][0]["clicks"] == [7, 38]
    assert {q["key"] for q in sc["new_queries"]} == {"scanned copy of aadhar card", "improve this image"}
    assert sc["brand_vs_other"]["after"]["brand"]["clicks"] == 1
    assert sc["position_groups"]["after"]["4–10 (page 1)"]["searches"] == 3
    assert sc["sitemaps"][0]["submitted"] == 20
    assert g.ga4_excluded == ["Springfield"]
    md = Path(data["report_file"]).read_text(encoding="utf-8")
    assert "Clicks: 39 → 79 (+103%)" in md and "| Organic Search | 48 → 92 |" in md
    assert "## Sitemaps" in md and "## Searches by position" in md


def test_opportunities_find_page_two_low_ctr_drops_and_recent_changes(site_dir, monkeypatch):
    monkeypatch.setattr(opportunities, "compare_ranges", lambda days, end=None: compare_ranges(days, end, today=TODAY))
    monkeypatch.setattr(memory, "date", type("D", (), {"today": staticmethod(lambda: TODAY), "fromisoformat": date.fromisoformat}))
    memory.log_change("demo", "/pan-card-scan", "new title", day="2026-12-01")
    res = opportunities.find(_fake(), site_dir)
    page2 = {o["key"]: o for o in res["page_two"]}
    assert "pan card scanner" in page2 and page2["pan card scanner"]["page"] == "/pan-card-scan"
    assert "recently_changed" in page2["pan card scanner"]
    low = {o["key"] for o in res["low_click_rate"]}
    assert {"scanned copy of aadhar card", "improve this image"} <= low
    dropped = {d["key"]: d["reason"] for d in res["dropped_pages"]}
    assert "/image-resizer" in dropped


def test_results_of_change_compares_per_day(site_dir):
    memory.log_change("demo", "/pan-card-scan", "PAN title", "pan card scanner", day="2026-11-19")
    g = _fake(boundary=date(2026, 11, 20))
    res = memory.results(g, site_dir, today=TODAY)
    item = res[0]
    assert item["before"]["clicks_per_day"] == round(7 / 28, 2)
    assert item["after"]["clicks_per_day"] == round(38 / item["after_days"], 2)


HTML = """<html><head><title>PAN Card Scanner – Scan &amp; Download PDF, No Upload | Demo</title>
<meta name="description" content="Free PAN card scanner: scan your PAN card with your phone.">
<link rel="canonical" href="https://demo.test/pan-card-scan">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
{"@type":"Question","name":"Do I need to scan the back of the PAN card?"}]}</script></head>
<body><main><h1>Scan PAN card to PDF</h1>
<p>A clean, real-size copy of your PAN card in one PDF. It is made on your device and never uploaded.</p>
<h2>A PAN card copy for any form</h2><img src="a.png"><a href="/other">x</a><a href="https://x.org/">y</a>
</main></body></html>"""


def test_audit_finds_keyword_gaps(tmp_path):
    f = tmp_path / "page.html"
    f.write_text(HTML, encoding="utf-8")
    res = audit.audit(str(f), "pan card scanner")
    assert res["h1"] == ["Scan PAN card to PDF"]
    assert res["keyword"]["in"]["title"] == 1 and res["keyword"]["in"]["h1"] == 0
    assert "Keyword not in h1." in res["warnings"] and "Keyword not in first paragraph." in res["warnings"]
    assert res["faq_count"] == 1 and "FAQPage" in res["structured_data"]
    assert res["images"]["missing_alt"] == 1


def test_audit_does_not_double_count_overlapping_variants(tmp_path):
    f = tmp_path / "p.html"
    f.write_text("<html><head><title>PAN Card Scanner</title></head><body><h1>x</h1></body></html>", encoding="utf-8")
    res = audit.audit(str(f), "pan card scanner", ["pan card scan"])
    assert res["keyword"]["in"]["title"] == 1


def test_audit_treats_20_kb_and_20kb_as_the_same(tmp_path):
    f = tmp_path / "k.html"
    f.write_text("<html><head><title>Resize Image to 20KB</title></head><body><main><h1>Resize image to 20 KB</h1></main></body></html>", encoding="utf-8")
    res = audit.audit(str(f), "resize image to 20kb")
    assert res["keyword"]["in"]["h1"] == 1 and res["keyword"]["in"]["title"] == 1
