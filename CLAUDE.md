# ClaudeCodeAssistantTemplate

Workspace for tasks that Claude Desktop can't do, does poorly, or does slowly — file system operations, shell commands, multi-file editing, code generation, builds, tests, git ops, etc.

## Safety Guards

- **No auto-commits** — never create git commits automatically. Only commit when explicitly asked.
- **No GitHub issue modifications** — do not create, close, comment on, or modify GitHub issues unless explicitly asked.

## Environment

- **Package manager:** `uv` (installed via Homebrew)
- **Python:** Use whatever version `uv` defaults to unless a task requires otherwise

### CRITICAL: Always Use uv — Never System Python or pip

```bash
# CORRECT
uv run python script.py
uv run pytest tests/
uv add package-name          # add dep to current pyproject.toml
uv sync                      # install all deps (including dev)
uv sync --no-dev             # production only

# WRONG — never do these
python3 script.py
pip install package-name
pip3 install package-name
.venv/bin/python script.py
```

**Rules:**
- **ALWAYS** use `uv run` to execute Python commands
- **ALWAYS** use `uv add` to add new dependencies
- **NEVER** use `python3`, `pip`, `pip3`, or direct `.venv/bin/python` paths
- **NEVER** install packages into system Python
- If a command fails, check that you're using `uv run` first
- The `.venv/` directory is managed by uv — do not create or activate manually

## Virtual Environment Strategy (Hybrid)

### Master venv
- Lives at project root (`.venv/`)
- Managed via `pyproject.toml`
- Contains universally useful packages (requests, httpx, rich, pandas, etc.)
- Use this by default for most tasks

### Ad-hoc task venvs
- Create when a task has conflicting, unusual, or heavy dependencies (e.g., pinned older versions, ML stacks)
- Place in a subdirectory: `tasks/<task-name>/.venv`
- Each gets its own `pyproject.toml`
- Clean up by deleting the task folder when done

## Project Structure

```
ClaudeCodeAssistantTemplate/
├── CLAUDE.md
├── pyproject.toml              # master venv deps
├── .venv/                      # master venv
├── .templates/task/             # templates for new tasks ({{NAME}} placeholder, substituted by sed)
├── Makefile                    # project commands — run `make` for help
├── proto-skills/               # reusable patterns catalog — check before planning any task
│   ├── index.md                # master table of all proto-skills
│   ├── <skill-name>.md         # detail docs for gotcha-heavy skills
│   └── sample_scripts/         # generalized, ready-to-copy scripts
├── tasks/                      # committable task directories (scripts, plans, reports, process docs)
│   └── YYYYMMDD-<task-name>/
│       ├── task.md             # user-written: goal, context, acceptance criteria
│       ├── process.md          # Claude-written: approach, tools, decisions, lessons learned
│       ├── pyproject.toml      # task-specific deps (if needed)
│       ├── .venv/
│       └── ...
├── build/                      # gitignored — final output artifacts only (docs, PDFs, images, app bundles)
│   └── YYYYMMDD-<task-name>/
│       └── ...                 # e.g., report_v2.docx, dashboard.png
├── scratch/                    # gitignored — ephemeral scripts, tooling, node_modules, temp deps
│   └── YYYYMMDD-<task-name>/   # mirrors task dir name
│       └── ...                 # e.g., generate.js, package.json, node_modules/
└── follow_up/                  # research notes, things to revisit
```

## Web Research & Browser Control

Use the lightest tool that gets the job done, in this order:

1. **WebSearch / WebFetch first** — fastest for public information, no browser needed
2. **Python scripts** — for scraping, API calls, or data processing that search/fetch can't handle
3. **Chrome browser** — use only when the above fail (e.g., complex JS-rendered sites, sites requiring the user's logged-in session)

### Chrome: Two Control Methods

- **Claude in Chrome MCP tools** (`mcp__claude-in-chrome__*`) — extension-based browser automation with screenshots, DOM interaction, form filling, etc.
- **AppleScript** (`mcp__applescript_execute`) — can send Apple Events to Chrome, including executing JavaScript in tabs. JS via Apple Events is enabled.

Use whichever method works best for the situation. AppleScript is useful when the MCP extension has trouble with a page or for extracting data directly from the DOM.

### Previewing Local Files in Chrome

Claude in Chrome MCP tools **cannot** screenshot or interact with `file://` URLs (browser security restriction). To preview local HTML/sites:

1. Start a local HTTP server in the background: `uv run python -m http.server 8000 --bind 127.0.0.1 --directory /path/to/dir`
2. Navigate Chrome to `http://localhost:8000/` instead of `file:///...`
3. Now screenshots, clicks, and all MCP tools work normally

### When to Ask the User for Help

If you're spending too many attempts fighting a website (broken UI, NaN values, elements not responding, login walls), **stop and ask the user to navigate manually**. Tell them which tab to use and what to search for. If the user is in a remote session and can't interact with the browser, they'll say "continue without me" and you should keep trying alternative approaches.

## Conventions

- Prefer `uv run` to auto-activate the correct venv
- **Creating tasks:** Use `make task_new name="My Task Name"` — this creates the full directory hierarchy (`tasks/`, `build/`, `scratch/`) with today's date prefix, kebab-cased name, and templated `task.md` + `process.md`
- **Task directory naming:** `YYYYMMDD-<task-name>` (e.g., `20260226-cranmore-trip-research`)
- **`task.md`** — written by the user. Contains the goal, context, and acceptance criteria. Read this first when starting a task.
- **`process.md`** — written by Claude. Document your approach, tools used, decisions, and lessons learned as you work.
- **`tasks/`** — scripts, process docs, plans, reports. Committed to git as reference for future similar tasks.
- **`build/`** — final output artifacts only (generated docs, PDFs, images, app bundles). Gitignored. Use the same `YYYYMMDD-<task-name>` folder name to match its corresponding task.
- **`scratch/`** — ephemeral scripts, tooling, and dependencies used to produce outputs (JS generators, `node_modules/`, `package.json`, temp Python scripts, downloaded data). Gitignored. Same `YYYYMMDD-<task-name>` naming. Can be deleted anytime without losing anything important.
- **`.templates/`** — committed templates used by the Makefile. Edit these to change what `make task_new` generates.
- **`.templates/options-analysis.html`** — HTML template for presenting multi-option decision analyses. Use it when a task involves comparing approaches, tools, or strategies. Copy it into the task's `build/` directory, substitute `{{NAME}}`, and fill in the options, pros/cons, comparison table, and code blocks. Serve locally to preview in Chrome.
- Keep task directories self-contained — scripts, data, and process docs together

## Proto-Skills

**Before planning a task**, check [`proto-skills/index.md`](proto-skills/index.md) for reusable scripts and patterns. Past tasks have produced proven solutions for web scraping and more — don't reinvent them.

**Using a proto-skill:**
- **Never modify files in other task directories.** Always copy what you need into your own task.
- Copy to `scratch/<task>/` for one-off usage, or to `tasks/<task>/scripts/` if the task will be repeated or the script is worth committing.
- Ready-to-copy sample scripts live in `proto-skills/sample_scripts/` — copy and edit for the task at hand.
- Adapt the copy for your specific needs (URLs, paths, patterns, etc.).

**Growing the catalog:**
- When a task produces a reusable script or pattern, add a row to `proto-skills/index.md`.
- If it has non-obvious gotchas or multiple variants, create a detail doc (`proto-skills/<skill-name>.md`) and link from the table.
- If it's common enough to warrant a ready-to-copy sample, add a generalized version to `proto-skills/sample_scripts/`.

## ⚠️ Shell Command Rules ⚠️

**Follow these rules for ALL bash commands to avoid permission prompts.**

> **When you need complex shell logic**, write a temp script to `/tmp` using the Write tool, then run it
> with `bash /tmp/script.sh` (or `uv run python /tmp/script.py`). Inside a script file, all shell features
> (pipes, substitution, comments, multi-line logic) work without triggering approval prompts. This is
> NOT the same as `bash -c '...'` — inline scripts still trigger the same checks. Prefer temp scripts
> over fighting the restrictions below.

### No command substitution
- ❌ `git commit -m "$(date)"`
- ✅ Split into two commands: first run `date`, then use the result

### No complex quoting in flag values
- ❌ `grep --include="*.py" pattern`
- ✅ `grep --include='*.py' pattern` or `grep -r pattern --include=\*.py`

### No command chaining (&&, ||, ;)
- ❌ `mkdir build && cmake ..`
- ✅ Issue each command separately, one per Bash tool call
- Exception: simple read-only pipes are fine (e.g., `git log --oneline | head -5`)

### No multiline constructs or heredocs
- ❌ Multi-line bash strings or heredocs in a single command
- ✅ Use the Write tool to create a file, then execute it
- ✅ Or break into sequential single-line commands
- For git commits: use `git commit -m 'single line message'` or write message to a temp file and use `git commit -F /tmp/msg.txt`

### No output redirection for writing files
- ❌ `echo "text" > file.txt` or `command >> file.txt`
- ✅ Use the Write or Edit tool instead

### No inline environment variables
- ❌ `VAR=value command`
- ✅ Use `env VAR=value command` or set variables separately

### No process substitution
- ❌ `diff <(cmd1) <(cmd2)`
- ✅ Write outputs to temp files first, then diff

### No backslash-escaped whitespace
- ❌ `find . -name foo\ bar.py`
- ❌ `cd /my\ path/with\ spaces`
- ✅ Use single quotes instead: `find . -name 'foo bar.py'`
- ✅ `cd '/my path/with spaces'`
- Never use `\ ` (backslash-space) to escape spaces in paths or arguments — always quote the whole argument with single quotes instead

### No backslash-escaped operators
- Do not use `\;`, `\|`, `\&`, `\<`, or `\>` in shell commands
- If a literal character is needed, use quoting instead (e.g., `';'`)

### No multi-line commands with # comments
- Do not write shell commands where a quoted newline is followed by a `#`-prefixed line
- Split into separate commands or remove the comment

### No background operators
- ❌ `command &`
- ✅ Use the `run_in_background` parameter on the Bash tool

### Prefer make targets and dedicated tools
- Use `make check`, `make lint`, `make build` etc. — single simple commands
- Use Read/Write/Edit/Grep/Glob tools instead of cat/echo/sed/grep/find

### General principle
When in doubt, break complex shell operations into multiple simple sequential commands. Prefer clarity over cleverness. One command per Bash tool call.

> **Remember**: if a command feels awkward because of the rules above, that's a signal to use a temp
> script in `/tmp` instead.
