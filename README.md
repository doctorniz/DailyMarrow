<div align="center">

# Daily Marrow

**A self-hosted daily news digest, set like a printed newspaper.**

Daily Marrow pulls RSS, Atom and YouTube feeds (about seventy out of the box), folds them into a single edition,
and serves it as a calm, newspaper-style front page with a built-in reader.
Pure Python standard library on the back end, one HTML file on the front. No accounts, no tracking, no AI.

[![Docker Build Test](https://github.com/doctorniz/DailyMarrow/actions/workflows/docker-build.yml/badge.svg)](https://github.com/doctorniz/DailyMarrow/actions/workflows/docker-build.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2ea44f)
![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

<img src="docs/desktop-light.png" alt="Daily Marrow front page in light mode" width="100%">

<sub>Rendered from a sample edition with placeholder headlines and images.</sub>

</div>

---

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Quick start](#quick-start)
- [Settings page](#settings-page)
- [Backups](#backups)
- [Server options](#server-options)
- [HTTP endpoints](#http-endpoints)
- [How it works](#how-it-works)
- [Project layout](#project-layout)
- [Testing](#testing)
- [License](#license)

## Features

- **Newspaper layout.** A lead story with a halftone-screened picture, picture cards for each desk, and multi-column newsprint for the rest.
- **Sectioned edition.** World, Australia, United Kingdom, United States, Europe, Middle East, Asia, Tech, Entertainment, Health and Sport out of the box, with a sticky section bar that tracks where you are.
- **Pick your countries and sports.** Tick boxes on the settings page add a desk for Canada, India, New Zealand, Ireland and more, and choose which of 14 sports (football, cricket, both rugby codes, AFL, tennis, F1, NBA, NFL and others) fill the Sport desk.
- **Weather row.** Choose a town in settings and a forecast row sits under the date: the next five days on desktop, just today on a phone. Forecasts come from [Open-Meteo](https://open-meteo.com/) (free, no API key) through the server, which caches them for 30 minutes, so readers' browsers never contact a third party.
- **Fair mixing.** Stories are deduplicated across the whole edition and interleaved by source, so no single outlet dominates the top of a section.
- **Built-in reader.** Click a story to read the extracted article text in a modal, with ads, navigation and paywall chrome stripped out, and a link back to the original.
- **Fresh on its own.** Fetches on startup when the edition is missing or stale, and a **Refresh** button re-prints it on demand (rate limited, so it is safe to expose).
- **Settings page.** At `/settings`, behind an admin password: tick and drag categories into order, add as many feeds and categories as you like, and back up or import everything as one OPML file. Saved on the server and applied without a restart.
- **Light and dark themes.** Follows the system setting, with a toggle that is remembered per browser.
- **Responsive.** Three columns on desktop, two on tablets (≤ 900 px) and one on phones (≤ 640 px).
- **Zero dependencies.** Runs on a stock Python 3.11 install or as a small Docker container.

## Screenshots

<table>
  <tr>
    <td width="72%"><img src="docs/desktop-dark.png" alt="Daily Marrow in dark mode"></td>
    <td width="28%"><img src="docs/mobile-light.png" alt="Daily Marrow on a phone"></td>
  </tr>
  <tr>
    <td align="center"><sub>Dark theme</sub></td>
    <td align="center"><sub>Phone layout</sub></td>
  </tr>
</table>

## Quick start

### With Docker (recommended)

```bash
git clone https://github.com/doctorniz/DailyMarrow.git
cd DailyMarrow
docker compose up -d
```

Open <http://localhost:5551>. The first edition is fetched in the background on startup and usually lands within a minute; reload the page once it is ready.

The compose file keeps `edition.json` and `settings.json` in a named volume (`news-data`), so rebuilding the image picks up front-end changes without losing the current edition or your settings. Then open <http://localhost:5551/settings> to choose your feeds (see [Settings page](#settings-page)).

To build and run the image by hand:

```bash
docker build -t daily-marrow .
docker run -d --name daily-marrow -p 5551:5551 -v news-data:/app/news daily-marrow
```

### Without Docker

Requires Python 3.11 or newer. There is nothing to install.

```bash
git clone https://github.com/doctorniz/DailyMarrow.git
cd DailyMarrow
python3 news_server.py
```

The server listens on <http://localhost:5551> and writes editions to `~/.hermes/news/` unless you set `NEWS_DIR`. You can also print an edition without starting the server:

```bash
NEWS_DIR=./news python3 news_fetch.py
```

> `edition.json` is generated, not committed. Until the first fetch finishes, the page shows *"No edition yet"*.

## Settings page

Feeds and timings are edited in the browser at **<http://localhost:5551/settings>** (also linked from the front page footer). Changes are saved to `settings.json` next to `edition.json` and apply straight away, with no rebuild or restart. In Docker that file lives in the `news-data` volume, so it survives image rebuilds.

<details>
<summary>What you can change there</summary>

The page has two tabs.

**Basic**

- **Categories.** Tick the categories that go in the edition and drag them into the order you want on the front page (the handle also moves with the arrow keys, Home and End). Open a category to tick which of its feeds are used. Switched-off categories and feeds stay in your list, ready to turn back on, but are not fetched.
- **Countries and sports.** Tick a country to add a category for it, and tick the sports you follow to fill the Sport category. Ticking only adds or removes the built-in feeds for that choice, so you can still edit them under Advanced.
- **Weather.** Search for a town or city, pick it, and choose Celsius or Fahrenheit. With no place chosen, the front page shows no weather row.
- **Printing schedule.** How old the edition may get before it is re-printed automatically (checked on startup and once a minute; 0 turns this off), and the minimum gap between refreshes.
- **Admin password.** Change it, which also signs out every other browser.

**Advanced**

- **Add a feed.** Paste a feed address, give it a name (or let it take the site's), and put it in any category, or in a new one made on the spot. Up to 1,000 feeds in 100 categories.
- **Categories and feeds.** Rename and remove categories; set each one's id, kind (`news`, or `curated` to collect without showing) and story cap; edit each feed's name, URL and maximum age in hours, or move it to another category. Feeds that failed in the last edition are flagged.
- **Back up and import.** Download your saved settings as one XML file, and load one back. See [Backups](#backups).
- **Restore the built-in feeds.** Drops your feed list and goes back to the defaults in `news_fetch.py`.

**Save** and **Save & re-print now** (which prints a fresh edition at once, skipping the refresh cooldown) cover both tabs.

</details>

### Signing in

The page changes how the server behaves, so it is behind an admin password.

- **First run.** Until a password exists, the server prints a one-time setup code to its log. Open `/settings`, enter the code and choose a password (at least 8 characters). With Docker, find the code with:

  ```bash
  docker compose logs daily-marrow | grep "setup code"
  ```

  A stranger who reaches the page first cannot claim it without that code.
- **Or set it yourself.** Set `NEWS_ADMIN_PASSWORD` and that password is used instead (it can then only be changed there).
- Passwords are stored as salted PBKDF2-SHA256 hashes in `settings.json`, which is written readable by the server's user only. Sign-ins last 12 hours, use an `HttpOnly`, `SameSite=Strict` cookie, and are limited to 10 attempts per IP every 10 minutes. If you expose the site to the internet, serve it over HTTPS (for example behind nginx) so the password is not sent in the clear. When the proxy passes `X-Forwarded-Proto: https` (nginx: `proxy_set_header X-Forwarded-Proto $scheme;`) and is listed in `NEWS_TRUSTED_PROXIES`, the sign-in cookie is also marked `Secure`.
- Forgot the password? Delete the `"admin"` entry from `settings.json` (or the whole file) and restart; a new setup code is printed.
- If `settings.json` gets damaged (say, by a bad hand edit), the settings page refuses to sign in or save rather than overwrite it, and says why. Fix the file, or delete it and restart.

## Backups

**Advanced → Back up & import** downloads `daily-marrow-settings-<date>.xml`. It is an [OPML 2.0](http://opml.org/spec2.opml) file, the format feed readers use for subscription lists: each category is an outline holding its feeds. Daily Marrow's own details (category ids, kinds and story caps, what is switched on, each feed's maximum age, the printing timings and the weather location) are kept in attributes under the `urn:daily-marrow:settings:1` namespace, which other readers ignore. The order of the categories is the order in the file. The admin password is never written to it.

Importing a file shows it on the settings page without saving it, so you can look it over first. Either:

- **Replace my settings** with the file, or
- **Add its feeds to mine**: categories are matched by id or name, feeds already present (same URL) are skipped, and your timings and weather stay as they are.

OPML exported from other feed readers works too. Top-level folders become categories, feeds in deeper folders join their top-level folder, and feeds outside any folder go into an "Imported" category. Files over 4 MB, files that declare a DOCTYPE or entities, and entries that are not `http(s)` addresses are refused.

## Server options

A few things are needed before the server starts, so they stay as environment variables (set in `docker-compose.yml`). The settings page shows their current values.

| Variable | Default | Description |
|---|---|---|
| `NEWS_PORT` | `5551` | Port the server listens on. |
| `NEWS_HOST` | `0.0.0.0` | Address the server binds to. |
| `NEWS_DIR` | `/app/news` in Docker, `~/.hermes/news` otherwise | Where `edition.json` and `settings.json` are kept. |
| `NEWS_STATIC_DIR` | The folder holding `news_server.py` if it contains `index.html`, else `NEWS_DIR` | Where `index.html`, `settings.html`, `fonts/` and the favicons are served from. |
| `NEWS_FETCHER` | `news_fetch.py` next to `news_server.py` | Fetcher script that refreshes run. |
| `NEWS_ADMIN_PASSWORD` | unset | Optional fixed admin password for the settings page. |
| `NEWS_TRUSTED_PROXIES` | `127.0.0.1,::1` | Reverse proxies (IPs or CIDR ranges) whose `X-Forwarded-For` header is believed, so rate limits apply per visitor. Behind nginx on the Docker host, add the bridge range, e.g. `127.0.0.1,::1,172.16.0.0/12`. |
| `FETCH_TTL_SECONDS` | `3600` | Starting value for the edition max age, until one is saved on the settings page. |
| `NEWS_REFRESH_COOLDOWN` | `900` | Starting value for the refresh cooldown, until one is saved on the settings page. |

Existing deployments keep working unchanged: `FETCH_TTL_SECONDS` and `NEWS_REFRESH_COOLDOWN` are honoured until you save the settings page once, after which the saved values win.

### Built-in feeds

Until you save your own list, the fetcher uses `DEFAULT_SECTIONS` at the top of [`news_fetch.py`](news_fetch.py): about seventy feeds across World, Australia, the UK, the US, Europe, Middle East, Asia, Tech, Entertainment, Health and Sport (football, cricket, rugby union, tennis and F1). The other countries and sports the settings page offers are listed there too, in `COUNTRIES` and `SPORTS`. The first section with stories becomes the lead. Any RSS 2.0, RSS 1.0 (RDF) or Atom feed works, including YouTube channel feeds (`https://www.youtube.com/feeds/videos.xml?channel_id=…`).

## HTTP endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | The front page. |
| `GET` | `/edition.json` | The current edition: sections, stories and any feed errors. |
| `GET` | `/read?url=<link>` | Extracted article text for the reader modal. Only links that appear in the current edition are accepted. |
| `POST` | `/refresh` | Starts a new fetch in the background. Returns `{"started": …, "running": …}`, plus `retry_in` while the cooldown is active. |
| `GET` | `/refresh-status` | Whether a fetch is running, when the last one started, its exit code and the current edition's print time (open pages use it to offer a newer edition). |
| `GET` | `/weather.json` | The forecast for the place chosen in settings, cached for 30 minutes. `{"enabled": false}` when none is chosen; `"unavailable": true` when Open-Meteo has not answered for three hours. |
| `GET` | `/settings` | The settings page. |
| `GET`, `POST` | `/api/settings` | Read or save settings. Needs an admin sign-in. |
| `POST` | `/api/settings/login`, `/logout`, `/password` | Admin sign-in, sign-out and password change. |
| `GET` | `/api/settings/export` | The settings as an OPML backup file. Needs an admin sign-in. |
| `POST` | `/api/settings/import` | Reads an OPML or backup file (sent as the request body) and returns it as a draft for the settings page, without saving. Needs an admin sign-in. |
| `GET` | `/api/weather/search?q=<place>` | Place search for the weather setting, through Open-Meteo's geocoder. Needs an admin sign-in. |
| `GET` | `/fonts/*`, `/favicon.*` | Static assets. |

Nothing else is served, so the server source and `.git` folder are never exposed.

## How it works

```
 ┌──────────────┐   RSS / Atom / YouTube   ┌───────────────┐   edition.json   ┌──────────────┐
 │  ~70 feeds   │ ───────────────────────▶ │ news_fetch.py │ ───────────────▶ │ news_server  │ ──▶ browser
 └──────────────┘    fetched in parallel   └───────────────┘   (NEWS_DIR)     │   :5551      │
                                                    ▲                         └──────┬───────┘
                                                    └──── startup if stale / POST /refresh
```

1. **Fetch.** `news_fetch.py` pulls every feed in parallel, drops stories older than each feed's max age, deduplicates by link, interleaves sources and writes `edition.json` atomically.
2. **Serve.** `news_server.py` serves the page and the edition, and runs the fetcher in a subprocess on startup, when the edition gets older than its max age, or on refresh.
3. **Read.** The `/read` extractor is built to be public-facing: it only fetches links already in the edition, over HTTPS, to hosts that resolve to public IPs, re-checks every redirect, caps response size, rate limits each client and rebuilds the article from plain text and images so no third-party script reaches the browser.

## Project layout

```
.
├── index.html            # the whole front end (vanilla JS and CSS)
├── settings.html         # the settings page
├── news_fetch.py         # feed fetcher, writes edition.json
├── news_server.py        # HTTP server, reader extractor, refresh endpoints
├── fonts/                # self-hosted web fonts
├── Dockerfile
├── docker-entrypoint.sh  # drops root and runs the server as an unprivileged user
├── docker-compose.yml
├── tests/                # unit and HTTP tests (stdlib unittest, no network)
├── test-docker.sh        # smoke test of the Docker image (CI runs it too)
├── docs/                 # README screenshots
├── .github/workflows/    # CI: unit tests, Docker build and smoke test
└── LICENSE
```

## Testing

The `tests/` folder holds unit and HTTP tests for the fetcher, the settings validation, the reader's article extractor and its fetch guards, rate limits, admin sign-in and the server's request handling. They use only the standard library, run a real server on a random local port, and never touch the network (feeds and article fetches use saved samples in `tests/fixtures/`). Run them with:

```bash
python -m unittest discover -s tests
```

Every push and pull request to `main` also runs these tests, then builds the Docker image and smoke-tests the running container in GitHub Actions. The checks cover the pages and APIs, the security headers, the first edition, that the server runs as a non-root user, the container health check and a clean shutdown. Any failed check fails the build. To run the same checks locally:

```bash
./test-docker.sh               # build the image, then test it
SKIP_BUILD=1 ./test-docker.sh  # test an image you already built
```

## License

[MIT](LICENSE). Use it however you want.
