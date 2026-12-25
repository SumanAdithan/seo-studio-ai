# SEO Studio

[![tests](https://github.com/SumanAdithan/seo-studio-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/SumanAdithan/seo-studio-ai/actions/workflows/tests.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**SEO tools for Claude (MCP) and a desktop app.** Ask Claude *"do the monthly SEO check"* and it pulls your Google Search Console and GA4 data, finds the easiest wins, checks which pages Google ignores, compares your page with the ones ranking above it, and remembers every change you make so next month it can tell you what actually worked.

Built for small sites run by one person: no SEO subscription and no dashboards to learn. Your data stays on your computer; the only network calls are read-only requests to the services you connect (Google, Bing, PageSpeed) and to the public pages you audit.

## What it does

- **Monthly report**: two equal periods (4 weeks by default) from Search Console and GA4: clicks, impressions, positions, pages, searches, new searches, countries, devices, rich results, Google Images, Discover, sitemaps, channels, sources (including AI assistants), landing pages, events. Bing numbers too, with a Bing key. Saved as Markdown.
- **Opportunities**: searches on page 2 (one push from page 1), pages with a low click rate for their position, new searches, pages that dropped.
- **Indexing check**: every sitemap URL through Search Console's URL Inspection: indexed or not, last crawl, canonical, rich-result problems.
- **Page audit**: title, description, headings, word count, where the keyword appears (title, H1, first paragraph, FAQ, URL), FAQ, structured data. Works on any URL, or on a page you saved yourself.
- **Page speed**: Core Web Vitals (LCP, INP, CLS) from PageSpeed Insights.
- **Groundwork for a keyword**: who ranks on page 1, how their pages differ from yours (length, sections, FAQ, keyword placement), and the questions people ask.
- **Market research**: rank ideas for new pages or tools by demand (Bing searches, Google Trends), competition (big brands vs small sites on page 1) and searches where Google already shows you.
- **Memory**: log each change; later it compares that page's numbers before and after, per day.

It only reads. It never changes your site or anything in Google: Claude suggests, you decide.

## Desktop app

![SEO Studio dashboard (example data)](docs/screenshots/dashboard.png)

The same tools without Claude, in a dark-theme app for Windows, macOS and Linux: a dashboard with up to 16 months of Google clicks and impressions, every change you logged and what happened 4 weeks later, monthly reports, every page with its index status, plus opportunities, competitor groundwork and research. Buttons run the tools; nothing is uploaded.

- **Download** from the [latest release](https://github.com/SumanAdithan/seo-studio-ai/releases/latest). No Python needed: the engine is inside.
  - **Windows**: `SEO.Studio_<version>_x64-setup.exe`. It isn't code-signed yet, so Windows may say **"Windows protected your PC"**: choose **More info → Run anyway**.
  - **macOS** (Apple chips): the `.dmg`. Drag SEO Studio to Applications. It isn't notarized by Apple, so the first time **right-click the app → Open → Open**. If macOS says the app "is damaged", run `xattr -dr com.apple.quarantine "/Applications/SEO Studio.app"` once in Terminal.
  - **Linux**: the `.AppImage` (any distribution: `chmod +x` it, then run it) or the `.deb` (Ubuntu, Debian: `sudo apt install ./SEO.Studio_*.deb`).
  - Every file is built from this repository by GitHub Actions ([release workflow](.github/workflows/release.yml)).
- First start: a short setup signs in to Google (your own Google Cloud "Desktop app" login file, see Full setup below), adds your site and brings in its history. Already use SEO Studio with Claude? Pick your existing data folder instead.
- Try it with made-up data: `python examples/make_demo_data.py demo-data`, then Settings → Data folder → Change.
- Developers: [`desktop/README.md`](desktop/README.md).

| Changes and their results | Pages |
|---|---|
| ![Changes timeline](docs/screenshots/changes.png) | ![Pages](docs/screenshots/pages.png) |

*Screenshots use the made-up example data, not a real site.*

## Try it in 2 minutes (no Google setup)

```bash
pip install seo-studio-ai
```

Add it to Claude Code (`.mcp.json` in your project) or Claude Desktop (`claude_desktop_config.json`):

```json
{ "mcpServers": { "seo-studio": { "command": "seo-studio" } } }
```

If `seo-studio` isn't on your PATH (for example inside a virtual environment), use its full path as the command. Then ask Claude: *"Audit https://example.com/pricing for the keyword 'pricing software'"* or *"Check the page speed of https://example.com"*. The audit needs no account at all; page speed works without one too, though Google's shared free quota is often used up, so a free PageSpeed key (step 3 below) makes it reliable.

## Full setup (free, about 20 minutes)

1. **Google Cloud project** (no billing needed): console.cloud.google.com → new project → enable **Google Search Console API**, **Google Analytics Data API** and **PageSpeed Insights API**.
2. **Sign-in**: Google Auth Platform → set up the consent screen (External, add yourself as a test user) → Clients → **Desktop app** → download the JSON → save it as `secrets/oauth-client.json` in your data folder (`seo-studio where` shows it). Then run `seo-studio login` and sign in. Access is read-only.
   - In "Testing" mode Google ends the sign-in after about a week; publish the app ("In production") to keep it, or run `seo-studio login` again.
   - A service-account key (`secrets/service-account.json`) works too, if your Google Cloud allows keys.
3. **PageSpeed key** (optional): APIs & Services → Credentials → API key, restricted to PageSpeed Insights → `secrets/pagespeed-api-key.txt`.
4. **Bing** (optional, real keyword numbers): bing.com/webmasters → import from Search Console → Settings → API access → key in `secrets/bing-api-key.txt`.
5. **Your site**: copy [`examples/site-profile.example.json`](examples/site-profile.example.json) to `sites/<id>/profile.json` in the data folder and fill in your domain, Search Console property, GA4 property ID and country.
6. Ask Claude to run `check_setup`.

## Google results for groundwork and research

Search results come from **providers**:

- **Saved pages** (always available): search Google yourself, save the results page with Ctrl+S into `sites/<id>/serp/inbox/`, and the tool reads it.
- **Serper.dev** (optional): put your own key in `secrets/serper-api-key.txt` (free starter credits).
- **Plug-ins**: your own Python file, listed in `config.json` in the data folder (`{"plugins": ["path/to/plugin.py"]}`), can add search, Google Trends or page providers. See [`providers.py`](src/seo_studio/providers.py) for the interface. Respect each service's terms in your plug-ins.

Google Trends is optional: without a Trends provider, download the "Interest over time" CSV from trends.google.com into `sites/<id>/research/inbox/`.

## Your data stays on your computer

Results are kept in a small SQLite database (`seo-studio.db`): every tool run, your changes and lessons, search results, and up to 16 months of daily Search Console numbers for history charts. Markdown reports are still written so you can read them without any app.

Everything lives in one data folder outside the code: `%APPDATA%\seo-studio` on Windows, `~/Library/Application Support/seo-studio` on macOS, `~/.config/seo-studio` on Linux, or any folder set in `SEO_STUDIO_HOME`. Site profiles, reports, memory and keys never go anywhere else.

## Results on the author's own sites

SEO Studio automates the monthly check I first did by hand on my own small, privacy-first tool site. From those checks (Oct–Dec 2026):

- moving the exact search words to the start of a page title took that page from **7 to 38 Google clicks** in four weeks;
- total Google clicks **roughly doubled** between two monthly checks, twice in a row;
- the first automated run showed two key pages were **never crawled at all**, a month after asking Google to index them.

Small site, small numbers, but real ones.

## Limits

- Search Console and GA4 only show your own sites; competitor numbers come from public pages.
- Bing numbers are lower than Google's: good for comparing ideas, not as Google volumes.
- Very new sites have little data; month-to-month numbers on small sites move a lot.
- Claude writes the suggestions; the tools measure. Check wording before you publish it.

## Local API (for apps)

`seo-studio api` starts a small HTTP API on `127.0.0.1` with a new secret token each time (it prints `{"port", "token"}`). The desktop app uses it to show sites, history and runs, and to start tools. See [`api.py`](src/seo_studio/api.py).

## Development

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"   # Windows: .venv\Scripts\pip
python -m pytest -q
```

Tests use a fake Google and their own empty data folder: no keys, no network. The desktop app's own steps are in [`desktop/README.md`](desktop/README.md).

## License

MIT © Suman Adithan
