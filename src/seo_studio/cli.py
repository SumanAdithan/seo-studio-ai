"""The `seo-studio` command.

    seo-studio          start the MCP server (what Claude Code / Claude Desktop runs)
    seo-studio login    sign in to Google once (read-only Search Console + GA4)
    seo-studio where    show the data folder
    seo-studio api      local API for the desktop app (127.0.0.1, prints {"port", "token"})
"""
import sys


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if cmd in ("serve", "mcp"):
        from .server import main as serve
        serve()
    elif cmd == "login":
        from . import login  # noqa: F401  (runs the sign-in on import)
    elif cmd == "api":
        from .api import main as api
        api(sys.argv[2:])
    elif cmd == "where":
        from .paths import HOME
        print(HOME)
    else:
        print(__doc__)
        sys.exit(1)
