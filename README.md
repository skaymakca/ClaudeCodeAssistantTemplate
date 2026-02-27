# Claude Code Assistant Template

A ready-to-use workspace template for [Claude Code](https://docs.anthropic.com/en/docs/claude-code) — Anthropic's CLI agent for software engineering tasks. Designed for research, multi-step projects, and anything that benefits from structured task management with an AI pair programmer.

Claude Code reads the `CLAUDE.md` file at the root of your project to understand conventions, tools, and project structure. This template provides that file along with scaffolding for organizing tasks, outputs, and scratch work.

## Quick Start

```bash
# 1. Clone the template
git clone https://github.com/nicksukru/ClaudeCodeAssistantTemplate.git my-workspace
cd my-workspace

# 2. Install Python dependencies (requires uv)
uv sync

# 3. Create your first task
make task_new name="My First Task"

# 4. Fill in the generated task.md with your goal and context
#    → tasks/YYYYMMDD-my-first-task/task.md

# 5. Open Claude Code and start working
claude
```

## Project Structure

The workspace uses a three-directory model to separate concerns:

```
my-workspace/
├── CLAUDE.md                    # Instructions for Claude Code (conventions, rules, tools)
├── Makefile                     # make task_new name="..." scaffolding
├── pyproject.toml               # Master venv dependencies
├── .templates/task/             # Templates for new tasks ({{NAME}} placeholder)
│   ├── task.md                  # User-written: goal, context, acceptance criteria
│   └── process.md               # Claude-written: approach, decisions, lessons learned
│
├── tasks/                       # Committed — scripts, plans, reports, process docs
│   └── YYYYMMDD-<task-name>/
│       ├── task.md              # You write this: what do you want done?
│       ├── process.md           # Claude writes this: how it was done
│       └── ...                  # Scripts, data, notebooks, etc.
│
├── build/                       # Gitignored — final output artifacts only
│   └── YYYYMMDD-<task-name>/    # e.g., report.docx, dashboard.png
│
└── scratch/                     # Gitignored — ephemeral tooling and temp files
    └── YYYYMMDD-<task-name>/    # e.g., node_modules/, temp scripts, downloaded data
```

### Why three directories?

- **`tasks/`** is committed to git. It's your knowledge base — every task leaves behind process docs, scripts, and decisions that inform future work.
- **`build/`** holds final deliverables. Gitignored because outputs are often large binaries (PDFs, images, app bundles).
- **`scratch/`** is for throwaway tooling — JS generators, `node_modules/`, temp Python scripts. Gitignored. Delete anytime without losing anything important.

## How Tasks Work

### `task.md` — You write this

Define what you want done: the goal, relevant context, and acceptance criteria. This is what Claude reads first when starting work on a task.

### `process.md` — Claude writes this

As Claude works, it documents its approach, tools used, decisions made, and lessons learned. This creates a reusable record for similar future tasks.

### Creating a task

```bash
make task_new name="Quarterly Sales Report"
# Creates:
#   tasks/20260227-quarterly-sales-report/task.md
#   tasks/20260227-quarterly-sales-report/process.md
#   build/20260227-quarterly-sales-report/
#   scratch/20260227-quarterly-sales-report/
```

## Makefile Commands

| Command | Description |
|---------|-------------|
| `make help` | Show available commands |
| `make task_new name="..."` | Create a new task with full directory scaffolding |

## Environment Requirements

- **[uv](https://docs.astral.sh/uv/)** — Python package manager (install via `brew install uv` or see [uv docs](https://docs.astral.sh/uv/getting-started/installation/))
- **Python 3.14+** — managed by uv, no manual install needed
- **Node.js** (optional) — only needed if your tasks involve docx generation or other JS-based tooling

### Important: Always use uv

The `CLAUDE.md` instructs Claude to always use `uv run` for Python commands and `uv add` for dependencies. Never use system Python or pip directly.

## macOS-Specific Features

This template includes two optional configurations for macOS users:

### AppleScript MCP Server (`.mcp.json`)

Configures the [AppleScript MCP Server](https://github.com/peakmojo/applescript-mcp), which gives Claude full Mac automation capabilities — interact with Notes, Calendar, Finder, run shell commands, and control Chrome via AppleScript. This is macOS-only.

### Claude in Chrome (`.claude/settings.json`)

Enables the [Claude in Chrome](https://chromewebstore.google.com/detail/claude-in-chrome/ecpihigajoanekhpgnbhijjhchnfkgpm) extension integration for browser automation — screenshots, clicks, form filling, and navigation via MCP. Works on any OS with Chrome, but the AppleScript fallback for stubborn pages is macOS-only.

### Not on macOS?

Both are optional. Remove `.mcp.json` if you don't need AppleScript automation. The Chrome extension works cross-platform if you have the extension installed.

## Customizing

- **Edit `CLAUDE.md`** to change Claude's behavior, conventions, and rules for your workflow.
- **Edit `.templates/task/`** to change what `make task_new` generates.
- **Edit `pyproject.toml`** to add or remove master venv dependencies.
- **Add Makefile targets** for common operations in your workflow.

## License

MIT
