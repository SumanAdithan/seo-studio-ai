"""Local HTTP API for the desktop app: 127.0.0.1 only, a fresh secret token on every start.

    seo-studio api [--port N] [--token T] [--exit-with-stdin]

Prints one JSON line on start: {"port": 51234, "token": "..."}; every request must send the header
X-SEO-Studio-Token with that token. Long tools run as background jobs.

GET  /api/health                         {"ok": true, "version": ...}
GET  /api/setup                          what is connected
GET  /api/sites                          sites with their profile summary
GET  /api/sites/<id>                     profile, lessons, changes
GET  /api/sites/<id>/daily[?start&end]   Search Console clicks/impressions per day (history)
GET  /api/sites/<id>/runs[?kind&limit]   recorded tool runs
GET  /api/sites/<id>/latest/<kind>       newest run of a kind (monthly, groundwork, research, ...)
GET  /api/runs/<run id>                  one run with its full result
GET  /api/runs/<run id>/file             the run's Markdown report as {"text": ...} (only files in the data folder)
POST /api/sites                          body: a site profile → creates the site
POST /api/sites/<id>/profile             body: profile fields to change → the saved profile
POST /api/sites/<id>/run/<tool>          body: the tool's arguments as JSON → {"job": id}
GET  /api/jobs/<job id>                  {"status": running|done|error, "result"|"error"}
"""
import inspect
import json
import os
import secrets
import socketserver
import sys
import threading
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from pathlib import Path

from pydantic import ValidationError

from . import __version__, db, memory, paths, server
from . import site as s

TOOLS = {
    "monthly_report": server.monthly_report, "find_opportunities": server.find_opportunities,
    "check_indexing": server.check_indexing, "page_speed": server.page_speed, "audit_page": server.audit_page,
    "groundwork": server.groundwork, "market_research": server.market_research,
    "results_of_change": server.results_of_change, "serp_lookup": server.serp_lookup,
    "log_change": server.log_change, "add_lesson": server.add_lesson,
}
JOBS: dict[str, dict] = {}


def _site_summary(name: str) -> dict:
    p = s.load(name)
    last = db.runs(name, "monthly", 1)
    return {"id": p.id, "name": p.name, "domain": p.domain, "country": p.country,
            "last_monthly_report": last[0]["created"] if last else None,
            "changes": len(memory.load(name)["changes"])}


def _short(err: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in err.errors())


def _run_file(run_id: int) -> str:
    """A run's Markdown file, only if it sits inside the data folder (the app never reads other files)."""
    found = db.run(run_id)
    if not found or not found.get("file"):
        raise KeyError(f"run {run_id} has no file")
    file = Path(found["file"]).resolve()
    if not file.is_relative_to(paths.HOME.resolve()) or not file.is_file():
        raise KeyError(f"run {run_id}: file not found in the data folder")
    return file.read_text(encoding="utf-8")


def _start_job(tool: str, args: dict) -> str:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"status": "running", "tool": tool}

    def work():
        try:
            JOBS[job].update(status="done", result=TOOLS[tool](**args))
        except Exception as err:  # noqa: BLE001 - report to the app instead of dying
            JOBS[job].update(status="error", error=f"{type(err).__name__}: {err}",
                             detail=traceback.format_exc(limit=3))

    threading.Thread(target=work, daemon=True).start()
    return job


def make_handler(token: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep stdout clean for the app
            pass

        def _send(self, code: int, body) -> None:
            data = json.dumps(body, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-SEO-Studio-Token")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):  # noqa: N802 - CORS preflight from the app's web view
            self._send(204, {})

        def _authorized(self) -> bool:
            if secrets.compare_digest(self.headers.get("X-SEO-Studio-Token", ""), token):
                return True
            self._send(401, {"error": "missing or wrong token"})
            return False

        def do_GET(self):  # noqa: N802
            if not self._authorized():
                return
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            parts = [p for p in url.path.split("/") if p][1:]  # drop "api"
            try:
                self._send(200, self._get(parts, q))
            except (KeyError, ValueError, IndexError) as err:
                self._send(404, {"error": str(err)})

        def _get(self, parts: list[str], q: dict):
            match parts:
                case ["health"]:
                    return {"ok": True, "version": __version__, "home": str(paths.HOME)}
                case ["setup"]:
                    return server.check_setup()
                case ["sites"]:
                    return [_site_summary(n) for n in s.names()]
                case ["sites", site]:
                    return server.get_site(site)
                case ["sites", site, "daily"]:
                    return db.daily(site, q.get("start"), q.get("end"))
                case ["sites", site, "runs"]:
                    return db.runs(site, q.get("kind"), int(q.get("limit", 50)))
                case ["sites", site, "latest", kind]:
                    found = db.runs(site, kind, 1)
                    return db.run(found[0]["id"]) if found else None
                case ["runs", run_id]:
                    found = db.run(int(run_id))
                    if not found:
                        raise KeyError(f"no run {run_id}")
                    return found
                case ["runs", run_id, "file"]:
                    return {"text": _run_file(int(run_id))}
                case ["jobs", job]:
                    return JOBS[job]
            raise KeyError("unknown path")

        def do_POST(self):  # noqa: N802
            if not self._authorized():
                return
            parts = [p for p in urlparse(self.path).path.split("/") if p][1:]
            length = int(self.headers.get("Content-Length") or 0)
            try:
                args = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, {"error": "body must be JSON"})
            match parts:
                case ["sites"]:
                    try:
                        profile = s.Profile.model_validate(args)
                    except ValidationError as err:
                        return self._send(400, {"error": _short(err)})
                    if profile.id in s.names():
                        return self._send(409, {"error": f"site '{profile.id}' already exists"})
                    s.save(profile)
                    return self._send(201, profile.model_dump())
                case ["sites", site, "profile"] if site in s.names():
                    try:
                        profile = s.Profile.model_validate({**s.load(site).model_dump(), **args, "id": site})
                    except ValidationError as err:
                        return self._send(400, {"error": _short(err)})
                    s.save(profile)
                    return self._send(200, profile.model_dump())
                case ["sites", site, "run", tool] if tool in TOOLS:
                    # "-" = no site (e.g. auditing any URL); only tools that take a site get one
                    if site != "-" and "site" in inspect.signature(TOOLS[tool]).parameters:
                        args["site"] = site
                    return self._send(202, {"job": _start_job(tool, args)})
            self._send(404, {"error": "unknown path or tool"})

    return Handler


class _LocalServer(ThreadingHTTPServer):
    """Skips HTTPServer's reverse-DNS lookup of the host name (socket.getfqdn), which can hang for 30+ s on some Macs.
    We only ever listen on 127.0.0.1, so the name isn't needed."""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name, self.server_port = host, port


def serve(port: int = 0, token: str | None = None, ready=None) -> None:
    token = token or secrets.token_urlsafe(24)
    httpd = _LocalServer(("127.0.0.1", port), make_handler(token))
    info = {"port": httpd.server_address[1], "token": token}
    if ready:
        ready(httpd, info)
    else:
        print(json.dumps(info), flush=True)
    httpd.serve_forever()


def main(argv: list[str]) -> None:
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 0
    token = argv[argv.index("--token") + 1] if "--token" in argv else None  # for testing the app in a browser
    if "--exit-with-stdin" in argv:
        # The desktop app holds our stdin open; when the app closes (or crashes) it closes, and we stop too.
        # Killing the process from outside isn't enough on Windows: launchers start Python as a separate child.
        def watch():
            try:
                while sys.stdin.buffer.read(1024):
                    pass
            finally:
                os._exit(0)

        threading.Thread(target=watch, daemon=True).start()
    try:
        serve(port, token)
    except KeyboardInterrupt:
        sys.exit(0)
