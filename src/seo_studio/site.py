"""Site profiles: one folder per site under sites/<id>/ with profile.json, memory.json and reports/."""
import json
from pathlib import Path

from pydantic import BaseModel, Field

from .paths import SECRETS, SITES  # noqa: F401  (SECRETS re-exported for older imports)


class Profile(BaseModel):
    id: str
    name: str
    domain: str = Field(description="https://example.com, no trailing slash")
    search_console_property: str = Field(
        description="As Search Console names it: 'sc-domain:example.com' or 'https://example.com/'"
    )
    ga4_property_id: str = Field(default="", description="Numbers only, e.g. 123456789")
    country: str = Field(default="US", description="Two-letter country for Google, Bing and Trends lookups, e.g. IN, US, GB")
    language: str = Field(default="en", description="Language for lookups, e.g. en")
    exclude_cities: list[str] = Field(
        default_factory=list, description="GA4 cities left out of visitor numbers, e.g. the owner's own city"
    )
    repo: str = Field(default="", description="Local folder of the site's code, for suggestions")
    page_files: dict[str, str] = Field(
        default_factory=dict, description="URL path -> code file that holds its title and text"
    )
    brand_terms: list[str] = Field(
        default_factory=list, description="Words that mean someone searched for the site by name, e.g. 'examplesite'"
    )
    keyword_groups: dict[str, list[str]] = Field(default_factory=dict)
    group_pages: dict[str, str] = Field(default_factory=dict, description="keyword group -> our page path, e.g. pan -> /pan-card-scan")
    competitors: dict[str, list[str]] = Field(default_factory=dict, description="group -> competitor URLs")
    notes: list[str] = Field(default_factory=list)


def folder(site: str) -> Path:
    path = SITES / site
    if not (path / "profile.json").exists():
        raise ValueError(f"Unknown site '{site}'. Known: {', '.join(names()) or 'none'}")
    return path


def names() -> list[str]:
    return sorted(p.name for p in SITES.iterdir() if (p / "profile.json").exists()) if SITES.exists() else []


def load(site: str) -> Profile:
    return Profile.model_validate_json((folder(site) / "profile.json").read_text(encoding="utf-8"))


def save(profile: Profile) -> Path:
    path = SITES / profile.id
    path.mkdir(parents=True, exist_ok=True)
    (path / "reports").mkdir(exist_ok=True)
    file = path / "profile.json"
    file.write_text(json.dumps(profile.model_dump(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return file


def page_path(profile: Profile, url: str) -> str:
    """'https://example.com/a?b' -> '/a'. Other domains (www. included) keep their full URL."""
    base = profile.domain.rstrip("/")
    if url.startswith(base):
        rest = url[len(base):].split("?")[0].split("#")[0]
        return rest or "/"
    return url
