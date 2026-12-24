import json
import os
import tempfile

import pytest

# Tests get their own empty data folder: never the real sites, keys or private plug-ins.
os.environ["SEO_STUDIO_HOME"] = tempfile.mkdtemp(prefix="seo-studio-test-")

from seo_studio import site as s  # noqa: E402
from seo_studio.dates import Range  # noqa: E402


class FakeGoogle:
    """Answers like Google, from rows given per period: {'before': {dims_tuple: rows}, 'after': {...}}."""

    email = "fake@test"

    def __init__(self, data, boundary):
        self.data = data
        self.boundary = boundary  # first day of the 'after' period

    def _side(self, rng: Range) -> str:
        return "after" if rng.start >= self.boundary else "before"

    def search(self, prop, rng, dimensions, row_limit=5000, search_type="web"):
        if search_type != "web":
            return []
        return self.data[self._side(rng)].get(tuple(dimensions), [])[:row_limit]

    def sitemaps(self, prop):
        return [{"path": "https://demo.test/sitemap.xml", "lastDownloaded": "2026-12-13T00:00:00Z", "errors": "0",
                 "warnings": "0", "contents": [{"type": "web", "submitted": "20"}]}]

    def search_filtered(self, prop, rng, filter_groups):
        url = filter_groups[0]["filters"][0]["expression"]
        return [r for r in self.data[self._side(rng)].get(("page",), []) if r["keys"][0] == url]

    def ga4(self, property_id, ranges, dimensions, metrics, exclude_cities, limit=200, only_channel="", order_by="sessions"):
        self.ga4_excluded = exclude_cities
        return self.data.get("ga4", {}).get(tuple(dimensions), [])

    def inspect(self, prop, url):
        return self.data.get("inspect", {}).get(url, {})


def row(key, clicks, imps, pos, *more):
    keys = [key, *more] if key is not None else []
    return {"keys": keys, "clicks": clicks, "impressions": imps, "ctr": clicks / imps if imps else 0, "position": pos}


@pytest.fixture
def site_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "SITES", tmp_path)
    profile = s.Profile(id="demo", name="Demo", domain="https://demo.test",
                        search_console_property="sc-domain:demo.test", ga4_property_id="1",
                        exclude_cities=["Springfield"])
    s.save(profile)
    (tmp_path / "demo" / "memory.json").write_text(json.dumps({"changes": [], "lessons": []}))
    return profile


@pytest.fixture(autouse=True)
def no_real_keys(tmp_path, monkeypatch):
    """Tests never call real Bing or PageSpeed, even on a PC that has the keys."""
    from seo_studio import bing, db, providers, speed
    monkeypatch.setattr(db, "file", lambda: tmp_path / "test.db")
    monkeypatch.setattr(bing, "KEY_FILE", tmp_path / "no-bing-key.txt")
    monkeypatch.setattr(speed, "KEY_FILE", tmp_path / "no-pagespeed-key.txt")
    providers.reset()
    yield
    providers.reset()
