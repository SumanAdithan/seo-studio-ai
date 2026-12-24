"""SQLite store for everything SEO Studio produces: one file, <data folder>/seo-studio.db.

Site profiles stay as editable JSON files; Markdown reports are still written for reading without the app.
The database is what the desktop app and history charts read. Opened per call (cheap), WAL mode so the MCP server
and the desktop app can read at the same time.
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import paths

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS changes (
    id INTEGER PRIMARY KEY, site TEXT NOT NULL, date TEXT NOT NULL,
    page TEXT NOT NULL, what TEXT NOT NULL, keyword TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS changes_site ON changes(site, date);

CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY, site TEXT NOT NULL, text TEXT NOT NULL, created TEXT NOT NULL,
    UNIQUE(site, text)
);

-- One row per tool run (monthly report, audit, groundwork, research, ...), with its full result as JSON
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY, site TEXT, kind TEXT NOT NULL, created TEXT NOT NULL,
    params TEXT NOT NULL DEFAULT '{}', result TEXT NOT NULL DEFAULT '{}', file TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS runs_site ON runs(site, kind, created);

-- Search Console numbers per day (whole site), for history charts
CREATE TABLE IF NOT EXISTS daily (
    site TEXT NOT NULL, date TEXT NOT NULL,
    clicks INTEGER NOT NULL, impressions INTEGER NOT NULL, ctr REAL NOT NULL, position REAL NOT NULL,
    PRIMARY KEY (site, date)
);

-- Search results cache: one per keyword per month
CREATE TABLE IF NOT EXISTS serp (
    site TEXT NOT NULL, keyword TEXT NOT NULL, month TEXT NOT NULL,
    fetched TEXT NOT NULL, source TEXT NOT NULL, data TEXT NOT NULL,
    PRIMARY KEY (site, keyword, month)
);
"""


def file():
    return paths.HOME / "seo-studio.db"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    con = sqlite3.connect(file(), timeout=10)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(SCHEMA)
        con.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
        yield con
        con.commit()
    finally:
        con.close()


def rows(sql: str, args: tuple = ()) -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]


def one(sql: str, args: tuple = ()) -> dict | None:
    found = rows(sql, args)
    return found[0] if found else None


def execute(sql: str, args: tuple = ()) -> int:
    with connect() as con:
        return con.execute(sql, args).lastrowid


def save_run(site: str | None, kind: str, params: dict, result: dict, file_path: str = "") -> int:
    return execute("INSERT INTO runs (site, kind, created, params, result, file) VALUES (?, ?, ?, ?, ?, ?)",
                   (site, kind, now(), json.dumps(params, ensure_ascii=False, default=str),
                    json.dumps(result, ensure_ascii=False, default=str), file_path))


def runs(site: str | None = None, kind: str | None = None, limit: int = 50) -> list[dict]:
    sql, args = "SELECT id, site, kind, created, params, file FROM runs WHERE 1=1", []
    if site:
        sql, args = sql + " AND site = ?", args + [site]
    if kind:
        sql, args = sql + " AND kind = ?", args + [kind]
    out = rows(sql + " ORDER BY id DESC LIMIT ?", tuple(args + [limit]))
    for r in out:
        r["params"] = json.loads(r["params"])
    return out


def run(run_id: int) -> dict | None:
    r = one("SELECT * FROM runs WHERE id = ?", (run_id,))
    if r:
        r["params"], r["result"] = json.loads(r["params"]), json.loads(r["result"])
    return r


def save_daily(site: str, days: list[dict]) -> int:
    with connect() as con:
        con.executemany(
            "INSERT OR REPLACE INTO daily (site, date, clicks, impressions, ctr, position) VALUES (?, ?, ?, ?, ?, ?)",
            [(site, d["date"], int(d["clicks"]), int(d["impressions"]), float(d.get("ctr", 0)), float(d.get("position", 0)))
             for d in days])
    return len(days)


def daily(site: str, start: str | None = None, end: str | None = None) -> list[dict]:
    sql, args = "SELECT date, clicks, impressions, ctr, position FROM daily WHERE site = ?", [site]
    if start:
        sql, args = sql + " AND date >= ?", args + [start]
    if end:
        sql, args = sql + " AND date <= ?", args + [end]
    return rows(sql + " ORDER BY date", tuple(args))
