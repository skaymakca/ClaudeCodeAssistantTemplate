# Web Scraping Pipeline

**Three-stage fallback chain** proven on 310 URLs (Disney trip research):

| Stage | Tool | Concurrency | Success Rate | When to Use |
|-------|------|-------------|-------------|-------------|
| 1 | `httpx` + `asyncio` | 12 connections | 78% (243/310) | Always start here |
| 2 | Retry with full browser headers | Serial | 0% (0/63) | Skip — rarely helps |
| 3 | Chrome via AppleScript JS | Serial | 98% (62/63) | JS-rendered sites |

## Sample Scripts

Generalized, ready-to-copy versions live in [`sample_scripts/`](sample_scripts/):

| Script | Stage | Dependencies |
|--------|-------|-------------|
| [`web_scraping_async.py`](sample_scripts/web_scraping_async.py) | 1 — async batch download | `httpx`, `beautifulsoup4`, `html2text` |
| [`web_scraping_retry.py`](sample_scripts/web_scraping_retry.py) | 2 — browser-header retry | `httpx`, `beautifulsoup4`, `html2text` |
| [`web_scraping_chrome.py`](sample_scripts/web_scraping_chrome.py) | 3 — Chrome AppleScript | stdlib only |

**To use:** Copy the scripts you need into your `scratch/<task>/` or `tasks/<task>/scripts/` directory and edit for your task — adjust `SKIP_PATTERNS`, `MAX_CONCURRENT`, `TIMEOUT`, etc. The scripts chain together: Stage 1 produces `failed.json`, Stages 2 and 3 consume it.

```bash
# Install deps (Stage 1 & 2 only)
uv add httpx beautifulsoup4 html2text

# Stage 1 — async download (handles ~80% of URLs)
uv run python web_scraping_async.py urls.txt output/

# Stage 2 — retry with browser headers (optional, rarely helps)
uv run python web_scraping_retry.py output/

# Stage 3 — Chrome fallback for JS-rendered sites
uv run python web_scraping_chrome.py output/
```

## How the Stages Work

**Stage 1** reads a text file of URLs (one per line), downloads each with 12 concurrent async connections, saves raw HTML to `html/`, extracts article text to `md/`, and tracks everything in `manifest.json`. Failed URLs go to `failed.json`.

**Stage 2** retries `failed.json` URLs with full `Sec-Ch-Ua` / `Sec-Fetch-*` headers, lower concurrency (5), and longer timeouts (45s). In practice this had 0% recovery rate — most failures are sites requiring JS execution, not just better headers. Consider skipping straight to Stage 3.

**Stage 3** drives Google Chrome via AppleScript to navigate to each remaining URL and extract `document.body.innerText`. Auto-detects the front Chrome window (or accepts `--window-id`). This handles JS-rendered sites that httpx can never fetch.

## Gotchas

- Use **window ID** (not index) — Chrome reorders windows during navigation, breaking index-based references. The sample script auto-detects the front window or accepts `--window-id`.
- Many content sites require actual JS execution — they check for it beyond just User-Agent strings. Browser headers alone won't work. Go straight to Chrome for failures.
- Track sources as you go rather than extracting them after the fact.
- The `extract_markdown()` function strips nav/header/footer/sidebar/ad elements and prefers `<main>` or `<article>` content. Adjust the class patterns for your target sites.
