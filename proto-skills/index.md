# Proto-Skills Catalog

Reusable scripts, patterns, and techniques accumulated across tasks. Copy from here instead of reinventing.

## Master Table

| # | Proto-Skill | Category | Key Files | Dependencies | Reusability |
|---|-------------|----------|-----------|-------------|-------------|
| 1 | [Web Scraping Pipeline](web-scraping.md) | Research | [`sample_scripts/web_scraping_*.py`](sample_scripts/) | `httpx`, `beautifulsoup4`, `html2text` | High |

**Path convention:** `tasks/.../` means `tasks/<source-task-name>/`. Scratch files are ephemeral but copyable.

**Sample scripts:** [`sample_scripts/`](sample_scripts/) contains generalized, ready-to-copy scripts. Copy them to your `scratch/<task>/` or `tasks/<task>/scripts/` directory and edit for the task at hand — it's easier to adapt a working script than to write one from scratch.
