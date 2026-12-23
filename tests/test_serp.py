from seo_studio import serp

GOOGLE = """<html><body><div id="search"><div id="rso">
<div data-hveid="1"><a href="https://play.google.com/store/apps/details?id=x"><h3>PAN QR Code Reader</h3></a><div class="VwiC3b">App</div></div>
<div data-hveid="2"><a href="/url?q=https://www.freedocscanner.com/pan-card-scanner/&amp;sa=U"><h3>PAN Card Scanner – Scan PAN Card to Image or PDF</h3></a><div class="VwiC3b">The PAN Card Scanner is a dedicated in-browser tool</div></div>
<div data-hveid="3"><a href="https://www.incometaxindia.gov.in/pan"><h3>PAN Verification</h3></a></div>
<div data-hveid="4"><a href="https://demo.test/pan-card-scan"><h3>PAN Card Scanner – Scan &amp; Download PDF</h3></a></div>
<div data-hveid="5"><a href="https://www.reddit.com/r/india/x"><h3>How do I scan my PAN?</h3></a></div>
</div>
<div data-q="How can I get a scanned copy of my PAN card?"></div><div data-q="Is e-PAN valid?"></div>
</div><div id="botstuff"><a href="/search?q=pan+card+scanner+online">pan card scanner online</a><a href="/search?q=x&start=10">Next</a></div></body></html>"""


def test_parse_reads_results_questions_and_related():
    d = serp.parse(GOOGLE)
    assert [r["domain"] for r in d["results"]] == ["play.google.com", "freedocscanner.com", "incometaxindia.gov.in",
                                                    "demo.test", "reddit.com"]
    kinds = {r["domain"]: r["kind"] for r in d["results"]}
    assert kinds["play.google.com"] == "skip" and kinds["incometaxindia.gov.in"] == "skip"
    assert kinds["freedocscanner.com"] == "site" and kinds["reddit.com"] == "forum"
    assert d["results"][1]["url"] == "https://www.freedocscanner.com/pan-card-scanner/"
    assert "dedicated in-browser" in d["results"][1]["snippet"]
    assert d["people_also_ask"] == ["How can I get a scanned copy of my PAN card?", "Is e-PAN valid?"]
    assert d["related_searches"] == ["pan card scanner online"]


def test_saved_page_in_inbox_is_used_and_cached(site_dir):
    (serp.inbox("demo") / "pan-card-scanner.html").write_text(GOOGLE, encoding="utf-8")
    got = serp.lookup("demo", ["pan card scanner"])
    assert got["pan card scanner"]["source"].startswith("saved page")
    assert serp.cached("demo", "pan card scanner")["results"][1]["domain"] == "freedocscanner.com"


def test_goto_links_use_resolved_address_or_the_shown_one():
    html = ('<div id="rso"><div data-hveid="1"><a href="/goto?url=AAA"><h3>One</h3><cite>https://freedocscanner.com › pan-card-scanner</cite></a></div>'
            '<div data-hveid="2"><a href="/goto?url=BBB"><h3>Two</h3><cite>https://docs.example.com › ... › Scanner</cite></a></div></div>')
    d = serp.parse(html, {"/goto?url=BBB": "https://docs.example.com/a/b/scanner"})
    assert [r["url"] for r in d["results"]] == ["https://freedocscanner.com/pan-card-scanner", "https://docs.example.com/a/b/scanner"]
