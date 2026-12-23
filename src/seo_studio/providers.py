"""Ways to get Google results, Google Trends numbers and pages that refuse a plain request.

Built in:
- saved pages: results pages you saved yourself with Ctrl+S (see serp.inbox), always available;
- Serper.dev search API with your own key in secrets/serper-api-key.txt (free starter credits).

Plug-ins: list Python files in <home>/config.json → {"plugins": ["C:/path/my_plugin.py"]}
(absolute, or relative to the data folder, e.g. "../plugins/my_plugin.py").
Each plug-in defines register(api) and calls api.add_search / api.add_trends / api.add_page with an object
that has the matching method below. Plug-ins are your own code and run with your permissions.
"""
import importlib.util
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Protocol

import requests

from .paths import CONFIG, SECRETS

SERPER_KEY = SECRETS / "serper-api-key.txt"


class SearchProvider(Protocol):
    name: str

    def search(self, keywords: list[str], country: str, language: str) -> dict:
        """{keyword: {"html": str, "links": {}} | {"results": [...], "people_also_ask": [...], "related_searches": [...]}
        | {"error": str}}"""


class TrendsProvider(Protocol):
    name: str

    def interest(self, batches: list[list[str]], country: str) -> list[dict]:
        """[{"terms": [...], "body": <Google Trends multiline JSON text> | None}, ...]"""


class PageProvider(Protocol):
    name: str

    def fetch(self, url: str) -> str:
        """The page's HTML."""


@dataclass
class Registry:
    search: list = field(default_factory=list)
    trends: list = field(default_factory=list)
    page: list = field(default_factory=list)
    loaded: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    # the api a plug-in's register() receives
    def add_search(self, p) -> None:
        self.search.append(p)

    def add_trends(self, p) -> None:
        self.trends.append(p)

    def add_page(self, p) -> None:
        self.page.append(p)


class Serper:
    """Google results through serper.dev (official-style API, your own key)."""

    name = "serper"

    def search(self, keywords: list[str], country: str, language: str) -> dict:
        key = SERPER_KEY.read_text(encoding="utf-8").strip()
        out = {}
        for kw in keywords:
            r = requests.post("https://google.serper.dev/search", timeout=30, headers={"X-API-KEY": key},
                              json={"q": kw, "gl": country.lower(), "hl": language})
            if r.status_code >= 400:
                out[kw] = {"error": f"Serper said {r.status_code}: {r.text[:200]}"}
                continue
            d = r.json()
            out[kw] = {
                "results": [{"position": i + 1, "title": o.get("title", ""), "url": o.get("link", ""),
                             "snippet": o.get("snippet", "")[:240]} for i, o in enumerate(d.get("organic", [])[:10])],
                "people_also_ask": [q.get("question") for q in d.get("peopleAlsoAsk", []) if q.get("question")],
                "related_searches": [q.get("query") for q in d.get("relatedSearches", []) if q.get("query")],
            }
        return out


_registry: Registry | None = None


def registry() -> Registry:
    global _registry
    if _registry is None:
        reg = Registry()
        plugins = []
        if CONFIG.exists():
            try:
                plugins = json.loads(CONFIG.read_text(encoding="utf-8")).get("plugins", [])
            except (json.JSONDecodeError, OSError) as err:
                reg.errors.append(f"config.json: {err}")
        for path in plugins:
            if not Path(path).is_absolute():
                path = str((CONFIG.parent / path).resolve())  # relative to the data folder
            try:
                spec = importlib.util.spec_from_file_location(f"seo_studio_plugin_{len(reg.loaded)}", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                module.register(reg)
                reg.loaded.append(path)
            except Exception as err:  # noqa: BLE001 - one broken plug-in must not stop the tool
                reg.errors.append(f"{path}: {err}")
        if SERPER_KEY.exists():
            reg.add_search(Serper())
        _registry = reg
    return _registry


def reset() -> None:
    """Forget loaded providers (tests, or after editing config.json)."""
    global _registry
    _registry = None
