#!/usr/bin/env python3
"""Stage 2: Retry failed URLs with enhanced browser-like headers.

Reads failed.json from Stage 1 and retries with full Sec-Ch-Ua / Sec-Fetch
headers, lower concurrency, and longer timeouts. In practice this rarely
recovers URLs that Stage 1 missed — most failures are sites that require
actual JS execution. Consider skipping straight to Stage 3 (Chrome).

Usage:
    uv run python web_scraping_retry.py [output_dir]

    output_dir defaults to "." — must contain manifest.json and failed.json
    from a prior Stage 1 run.

Dependencies: httpx, beautifulsoup4, html2text
"""

import asyncio
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import html2text
import httpx
from bs4 import BeautifulSoup

# ── Configuration ──────────────────────────────────────────────────────────
# Lower concurrency and longer timeout than Stage 1 to be gentler.
MAX_CONCURRENT = 5
TIMEOUT = 45
DELAY_BETWEEN = 0.5  # seconds between requests

# Full browser-like headers — some sites check for Sec-* headers.
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.6778.109 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Ch-Ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"macOS"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}


# ── Helpers (same as Stage 1) ─────────────────────────────────────────────

def sanitize_filename(url: str) -> str:
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "")
    path = parsed.path.strip("/").replace("/", "_")
    if not path:
        path = "index"
    base = f"{domain}__{path}"
    if len(base) > 120:
        base = base[:120]
    url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
    return f"{base}__{url_hash}"


def extract_markdown(html_content: str, url: str) -> str:
    soup = BeautifulSoup(html_content, "html.parser")
    for tag in soup.find_all(
        ["nav", "header", "footer", "aside", "script", "style", "noscript", "iframe"]
    ):
        tag.decompose()
    for tag in soup.find_all(
        class_=re.compile(
            r"(sidebar|nav|menu|footer|header|ad|cookie|popup|modal)", re.I
        )
    ):
        tag.decompose()
    main = (
        soup.find("main")
        or soup.find("article")
        or soup.find(class_=re.compile(r"(content|post|entry|article)", re.I))
    )
    if main:
        source_html = str(main)
    else:
        body = soup.find("body")
        source_html = str(body) if body else str(soup)
    h = html2text.HTML2Text()
    h.ignore_links = False
    h.ignore_images = True
    h.body_width = 0
    h.ignore_emphasis = False
    md_text = h.handle(source_html)
    return (
        f"<!-- Source: {url} -->\n"
        f"<!-- Downloaded (retry): {time.strftime('%Y-%m-%d %H:%M:%S')} -->\n\n"
        f"{md_text.strip()}\n"
    )


# ── Download logic ─────────────────────────────────────────────────────────

async def download_url(client, url, semaphore, manifest, still_failed, out_dir):
    filename = sanitize_filename(url)
    html_dir = out_dir / "html"
    md_dir = out_dir / "md"

    async with semaphore:
        await asyncio.sleep(DELAY_BETWEEN)
        try:
            resp = await client.get(url, follow_redirects=True, timeout=TIMEOUT)
            if resp.status_code >= 400:
                still_failed.append(
                    {"url": url, "status": resp.status_code, "error": f"HTTP {resp.status_code}"}
                )
                return

            html_content = resp.text
            html_path = html_dir / f"{filename}.html"
            html_path.write_text(html_content, encoding="utf-8")
            md_content = extract_markdown(html_content, url)
            md_path = md_dir / f"{filename}.md"
            md_path.write_text(md_content, encoding="utf-8")
            manifest[url] = {
                "status": "ok",
                "http_status": resp.status_code,
                "type": "html_retry",
                "html_path": str(html_path.relative_to(out_dir)),
                "md_path": str(md_path.relative_to(out_dir)),
                "size_bytes": len(html_content),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            print(f"  OK: {url}")
        except Exception as e:
            still_failed.append({"url": url, "error": str(e)})
            print(f"  FAIL: {url} — {e}")


async def main():
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    failed_path = out_dir / "failed.json"
    manifest_path = out_dir / "manifest.json"

    if not failed_path.exists():
        print(f"No failed.json found in {out_dir} — run Stage 1 first.")
        sys.exit(1)

    failed = json.loads(failed_path.read_text())
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    urls = [f["url"] for f in failed]
    print(f"Retrying {len(urls)} failed URLs with browser-like headers...")

    still_failed: list = []
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)

    async with httpx.AsyncClient(headers=HEADERS) as client:
        tasks = [
            download_url(client, url, semaphore, manifest, still_failed, out_dir)
            for url in urls
        ]
        await asyncio.gather(*tasks)

    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    failed_path.write_text(json.dumps(still_failed, indent=2), encoding="utf-8")

    recovered = len(urls) - len(still_failed)
    print(f"\nRecovered: {recovered}/{len(urls)}, Still failed: {len(still_failed)}")
    if still_failed:
        print(f"Remaining failures in: {failed_path}  (feed to chrome stage)")


if __name__ == "__main__":
    asyncio.run(main())
