"""Where SEO Studio keeps its data: never inside the code folder.

SEO_STUDIO_HOME (environment variable) wins; otherwise a standard per-user folder:
Windows %APPDATA%\\seo-studio, macOS ~/Library/Application Support/seo-studio, Linux ~/.config/seo-studio.

    <home>/sites/<id>/      profile.json, memory.json, reports/, groundwork/, research/, serp/ (cache)
    <home>/secrets/         Google sign-in, API keys (never shared)
    <home>/config.json      optional: {"plugins": ["path/to/plugin.py", ...]}
"""
import os
import sys
from pathlib import Path


def home() -> Path:
    env = os.environ.get("SEO_STUDIO_HOME")
    if env:
        path = Path(env).expanduser()
    elif sys.platform == "win32":
        path = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "seo-studio"
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / "seo-studio"
    else:
        path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "seo-studio"
    path.mkdir(parents=True, exist_ok=True)
    return path


HOME = home()
SITES = HOME / "sites"
SECRETS = HOME / "secrets"
CONFIG = HOME / "config.json"
SITES.mkdir(exist_ok=True)
SECRETS.mkdir(exist_ok=True)
