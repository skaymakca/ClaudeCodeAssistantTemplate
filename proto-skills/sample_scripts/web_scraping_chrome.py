#!/usr/bin/env python3
"""Stage 3: Fetch remaining URLs via Chrome + AppleScript.

Uses AppleScript to drive Google Chrome — navigates to each URL and
extracts page text via JavaScript. This handles JS-rendered sites that
httpx can't fetch. Requires Chrome to be running on macOS.

Usage:
    uv run python web_scraping_chrome.py [output_dir] [--window-id ID]

    output_dir   Directory containing failed.json from prior stages (default: ".")
    --window-id  Chrome window ID to use (default: auto-detect front window)

To find your Chrome window ID manually:
    osascript -e 'tell application "Google Chrome" to get id of front window'

Output:
    output_dir/
        md/                  Markdown files for each successfully fetched URL
        chrome_results.json  Raw text results from Chrome
        manifest.json        Updated with chrome-fetched URLs
        failed.json          Updated — only truly unfetchable URLs remain

Dependencies: none beyond stdlib (uses osascript subprocess)
"""

import json
import subprocess
import sys
import time
from pathlib import Path
from hashlib import md5
from urllib.parse import urlparse


# ── Configuration ──────────────────────────────────────────────────────────
NAV_DELAY = 5       # seconds to wait for page load
TIMEOUT = 20        # seconds before giving up on a page
MAX_TEXT = 40000     # character limit for extracted text
TAB_INDEX = 2       # which tab to navigate (avoids clobbering tab 1)


# ── Helpers ────────────────────────────────────────────────────────────────

def get_front_window_id() -> int:
    """Auto-detect the ID of Chrome's front window."""
    result = subprocess.run(
        ["osascript", "-e",
         'tell application "Google Chrome" to get id of front window'],
        capture_output=True, text=True, timeout=10,
    )
    if result.returncode != 0:
        print(f"Error getting Chrome window ID: {result.stderr.strip()}")
        print("Make sure Google Chrome is running.")
        sys.exit(1)
    return int(result.stdout.strip())


def sanitize_filename(url: str) -> str:
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "")
    path = parsed.path.strip("/").replace("/", "_")
    if not path:
        path = "index"
    base = f"{domain}__{path}"
    if len(base) > 120:
        base = base[:120]
    url_hash = md5(url.encode()).hexdigest()[:8]
    return f"{base}__{url_hash}"


def fetch_url_via_chrome(url: str, window_id: int) -> str:
    """Navigate Chrome to a URL and extract page text via AppleScript."""
    # Escape double quotes in URL for AppleScript string
    safe_url = url.replace('"', '\\"')
    script = (
        'tell application "Google Chrome"\n'
        f'    set theWindow to (first window whose id is {window_id})\n'
        f'    set theTab to tab {TAB_INDEX} of theWindow\n'
        f'    set URL of theTab to "{safe_url}"\n'
        f'    delay {NAV_DELAY}\n'
        f'    set pageText to execute theTab javascript '
        f'"document.body.innerText.substring(0, {MAX_TEXT})"\n'
        '    return pageText\n'
        'end tell'
    )
    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True, text=True, timeout=TIMEOUT,
    )
    return result.stdout.strip()


# ── Main ───────────────────────────────────────────────────────────────────

def main():
    # Parse args
    out_dir = Path(".")
    window_id = None
    args = sys.argv[1:]
    while args:
        arg = args.pop(0)
        if arg == "--window-id" and args:
            window_id = int(args.pop(0))
        elif not arg.startswith("-"):
            out_dir = Path(arg)

    failed_path = out_dir / "failed.json"
    manifest_path = out_dir / "manifest.json"
    results_path = out_dir / "chrome_results.json"
    md_dir = out_dir / "md"
    md_dir.mkdir(parents=True, exist_ok=True)

    if not failed_path.exists():
        print(f"No failed.json found in {out_dir} — run Stage 1 first.")
        sys.exit(1)

    failed = json.loads(failed_path.read_text())
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    # Deduplicate URLs (normalize trailing slashes)
    seen = set()
    urls = []
    for entry in failed:
        normalized = entry["url"].rstrip("/")
        if normalized not in seen:
            seen.add(normalized)
            urls.append(entry["url"])

    if window_id is None:
        window_id = get_front_window_id()
    print(f"Fetching {len(urls)} URLs via Chrome (window ID: {window_id})...")

    results = []
    still_failed = []

    for i, url in enumerate(urls):
        print(f"  [{i + 1}/{len(urls)}] {url}")
        try:
            text = fetch_url_via_chrome(url, window_id)
            if text and len(text) > 10:
                results.append({"url": url, "text": text})
                # Save as markdown
                filename = sanitize_filename(url)
                md_path = md_dir / f"{filename}.md"
                md_content = (
                    f"<!-- Source: {url} -->\n"
                    f"<!-- Fetched via Chrome: {time.strftime('%Y-%m-%d %H:%M:%S')} -->\n\n"
                    f"{text}\n"
                )
                md_path.write_text(md_content, encoding="utf-8")
                manifest[url] = {
                    "status": "ok",
                    "type": "chrome",
                    "md_path": str(md_path.relative_to(out_dir)),
                    "size_bytes": len(text),
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
                print(f"    OK ({len(text)} chars)")
            else:
                still_failed.append({"url": url, "error": "empty response"})
                print(f"    EMPTY")
        except subprocess.TimeoutExpired:
            still_failed.append({"url": url, "error": "timeout"})
            print(f"    TIMEOUT")
        except Exception as e:
            still_failed.append({"url": url, "error": str(e)})
            print(f"    ERROR: {e}")

    # Write outputs
    results_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    failed_path.write_text(json.dumps(still_failed, indent=2), encoding="utf-8")

    ok = sum(1 for r in results if r["text"])
    print(f"\nDone! {ok}/{len(urls)} fetched successfully")
    if still_failed:
        print(f"Still failed: {len(still_failed)} — see {failed_path}")


if __name__ == "__main__":
    main()
