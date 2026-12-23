from datetime import date

from seo_studio import bing, trends


def test_last_full_months():
    assert bing.last_months(3, today=date(2026, 12, 21)) == (date(2026, 9, 1), date(2026, 11, 30))


def test_trends_body_and_csv_parse():
    body = ')]}\',\n{"default":{"timelineData":[{"value":[50,10]},{"value":[70,30]},{"value":[90,20]},{"value":[100,40]}]}}'
    s = trends._series_from_body(body, ["a", "b"])
    assert s == {"a": [50, 70, 90, 100], "b": [10, 30, 20, 40]}
    assert trends._summary(s["a"])["direction"] == "rising"
    csv_text = "Category: All categories\n\nWeek,qr code generator: (India),passport photo: (India)\n2025-12-21,80,10\n2025-12-28,100,<1\n"
    assert trends.series_from_csv(csv_text) == {"qr code generator": [80.0, 100.0], "passport photo": [10.0, 0.5]}


def test_bing_related_keeps_only_real_matches():
    assert bing.related_ok("signature resize", "signature resize 20kb")
    assert not bing.related_ok("signature resize", "the")
    assert not bing.related_ok("signature resize", "sign up")
    assert not bing.related_ok("blur image", "xxx blue video")
    assert bing.related_ok("qr code generator", "free qr code")


def test_bing_site_report_compares_two_periods(monkeypatch):
    from seo_studio.dates import Range
    ms = lambda d: f"/Date({int(__import__('datetime').datetime(d.year, d.month, d.day, tzinfo=__import__('datetime').timezone.utc).timestamp() * 1000)})/"  # noqa: E731
    before, after = Range(date(2026, 11, 1), date(2026, 11, 28)), Range(date(2026, 11, 29), date(2026, 12, 26))
    data = {
        "GetRankAndTrafficStats": [{"Date": ms(date(2026, 11, 10)), "Clicks": 3, "Impressions": 40},
                                   {"Date": ms(date(2026, 12, 10)), "Clicks": 9, "Impressions": 120}],
        "GetQueryStats": [{"Date": ms(date(2026, 12, 7)), "Query": "image compressor", "Clicks": 5, "Impressions": 60, "AvgImpressionPosition": 6.0}],
        "GetPageStats": [{"Date": ms(date(2026, 12, 7)), "Query": "https://demo.test/image-compressor", "Clicks": 5, "Impressions": 60, "AvgImpressionPosition": 6.0}],
    }
    monkeypatch.setattr(bing, "_get", lambda method, **kw: data[method])
    r = bing.site_report("https://demo.test/", before, after)
    assert r["totals"] == {"before": {"clicks": 3, "impressions": 40}, "after": {"clicks": 9, "impressions": 120}}
    assert r["queries"][0] == {"key": "image compressor", "clicks": [0, 5], "impressions": [0, 60], "position": [None, 6.0]}
    monkeypatch.setattr(bing, "_get", lambda method, **kw: [])
    assert bing.site_report("https://demo.test/", before, after)["empty"]


def test_trends_fallback_reads_downloaded_csv(tmp_path):
    (tmp_path / "multiTimeline.csv").write_text(
        "Category: All categories\n\nWeek,qr code generator: (India),signature resize: (India)\n"
        "2025-12-21,80,10\n2025-12-28,90,12\n2026-01-04,100,15\n2026-01-11,100,20\n", encoding="utf-8")
    r = trends.from_inbox(tmp_path, ["qr code generator", "signature resize", "image to text"])
    assert r["by_keyword"]["qr code generator"]["average"] == 92.5
    assert r["by_keyword"]["signature resize"]["direction"] == "rising"
    assert r["not_loaded"] == ["image to text"]
