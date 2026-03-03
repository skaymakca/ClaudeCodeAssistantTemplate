#!/usr/bin/env python3
"""Stage 1: Async batch downloader using httpx.

Reads a list of URLs (one per line) from a text file, downloads each
concurrently, saves raw HTML and extracted markdown. Produces a
manifest.json tracking status and a failed.json for the retry stages.

Usage:
    uv run python web_scraping_async.py urls.txt [output_dir]

Output structure:
    output_dir/
        html/           Raw HTML files
        md/             Extracted markdown
        pdf/            PDF files (if any URLs point to PDFs)
        manifest.json   Per-URL status (ok / failed / skipped)
        failed.json     URLs that failed (input for retry/chrome stages)

Typical workflow — copy this script to scratch/<task>/, edit as needed:
    1. Run this script first (handles ~75-80% of URLs)
    2. Run web_scraping_retry.py on failed.json (rarely recovers more)
    3. Run web_scraping_chrome.py on failed.json (handles JS-rendered sites)

Dependencies: httpx, beautifulsoup4, html2text
    uv add httpx beautifulsoup4 html2text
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
# Adjust these for your task. More concurrency = faster but more likely to
# trigger rate limiting. Increase TIMEOUT for slow sites.
MAX_CONCURRENT = 12
TIMEOUT = 30  # seconds per request

# Substring patterns for URLs to skip automatically.
# Add paywalled sites, login walls, etc.
SKIP_PATTERNS: list[str] = [
    # "example.com/premium",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


# ── Helpers ────────────────────────────────────────────────────────────────

def load_urls(path: Path) -> list[str]:
    """Read URLs from a text file, one per line. Skips blank lines and comments."""
    urls = set()
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.add(line.rstrip(".,;:!?)"))
    return sorted(urls)


def sanitize_filename(url: str) -> str:
    """Create a filesystem-safe filename from a URL."""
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


def should_skip(url: str) -> bool:
    return any(p in url for p in SKIP_PATTERNS)


def is_pdf_url(url: str) -> bool:
    return url.lower().endswith(".pdf")


def extract_markdown(html_content: str, url: str) -> str:
    """Strip boilerplate from HTML and convert to markdown."""
    soup = BeautifulSoup(html_content, "html.parser")

    # Remove non-content elements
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

    # Find main content area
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
    h.body_width = 0  # no wrapping
    h.ignore_emphasis = False
    md_text = h.handle(source_html)

    return (
        f"<!-- Source: {url} -->\n"
        f"<!-- Downloaded: {time.strftime('%Y-%m-%d %H:%M:%S')} -->\n\n"
        f"{md_text.strip()}\n"
    )


# ── Download logic ─────────────────────────────────────────────────────────

async def download_url(
    client: httpx.AsyncClient,
    url: str,
    semaphore: asyncio.Semaphore,
    manifest: dict,
    failed: list,
    html_dir: Path,
    md_dir: Path,
    pdf_dir: Path,
    out_dir: Path,
):
    if should_skip(url):
        manifest[url] = {
            "status": "skipped",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        return

    filename = sanitize_filename(url)

    async with semaphore:
        try:
            resp = await client.get(url, follow_redirects=True, timeout=TIMEOUT)
            status = resp.status_code

            if status >= 400:
                failed.append({"url": url, "status": status, "error": f"HTTP {status}"})
                manifest[url] = {
                    "status": "failed",
                    "http_status": status,
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
                return

            content_type = resp.headers.get("content-type", "")

            if is_pdf_url(url) or "application/pdf" in content_type:
                pdf_path = pdf_dir / f"{filename}.pdf"
                pdf_path.write_bytes(resp.content)
                manifest[url] = {
                    "status": "ok",
                    "http_status": status,
                    "type": "pdf",
                    "path": str(pdf_path.relative_to(out_dir)),
                    "size_bytes": len(resp.content),
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
            else:
                html_content = resp.text
                html_path = html_dir / f"{filename}.html"
                html_path.write_text(html_content, encoding="utf-8")
                md_content = extract_markdown(html_content, url)
                md_path = md_dir / f"{filename}.md"
                md_path.write_text(md_content, encoding="utf-8")
                manifest[url] = {
                    "status": "ok",
                    "http_status": status,
                    "type": "html",
                    "html_path": str(html_path.relative_to(out_dir)),
                    "md_path": str(md_path.relative_to(out_dir)),
                    "size_bytes": len(html_content),
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }

        except httpx.TimeoutException:
            failed.append({"url": url, "error": "timeout"})
            manifest[url] = {
                "status": "failed",
                "error": "timeout",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
        except Exception as e:
            failed.append({"url": url, "error": str(e)})
            manifest[url] = {
                "status": "failed",
                "error": str(e),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }


async def main():
    if len(sys.argv) < 2:
        print("Usage: uv run python web_scraping_async.py urls.txt [output_dir]")
        sys.exit(1)

    urls_file = Path(sys.argv[1])
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(".")

    urls = load_urls(urls_file)
    print(f"Found {len(urls)} unique URLs to download")

    html_dir = out_dir / "html"
    md_dir = out_dir / "md"
    pdf_dir = out_dir / "pdf"
    manifest_path = out_dir / "manifest.json"
    failed_path = out_dir / "failed.json"

    for d in (html_dir, md_dir, pdf_dir):
        d.mkdir(parents=True, exist_ok=True)

    manifest: dict = {}
    failed: list = []
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)

    async with httpx.AsyncClient(headers=HEADERS) as client:
        tasks = [
            download_url(client, url, semaphore, manifest, failed,
                         html_dir, md_dir, pdf_dir, out_dir)
            for url in urls
        ]
        done = 0
        total = len(tasks)
        for coro in asyncio.as_completed(tasks):
            await coro
            done += 1
            if done % 25 == 0 or done == total:
                print(f"  Progress: {done}/{total}")

    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    failed_path.write_text(json.dumps(failed, indent=2), encoding="utf-8")

    ok = sum(1 for v in manifest.values() if v["status"] == "ok")
    skipped = sum(1 for v in manifest.values() if v["status"] == "skipped")
    fail = sum(1 for v in manifest.values() if v["status"] == "failed")
    print(f"\nDone! OK: {ok}, Skipped: {skipped}, Failed: {fail}")
    print(f"Manifest: {manifest_path}")
    if fail:
        print(f"Failed:   {failed_path}  (feed to retry or chrome stage)")


if __name__ == "__main__":
    asyncio.run(main())
