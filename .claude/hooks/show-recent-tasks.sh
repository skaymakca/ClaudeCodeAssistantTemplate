#!/usr/bin/env bash
# SessionStart hook: show a tabular overview of the 10 most recent tasks
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TASKS_DIR="$PROJECT_ROOT/tasks"
BUILD_DIR="$PROJECT_ROOT/build"
SCRATCH_DIR="$PROJECT_ROOT/scratch"

if [ ! -d "$TASKS_DIR" ]; then
  exit 0
fi

# Format 1024-based KB to Finder-style display (1000-based SI units)
format_size() {
  local kb="$1"
  if [ "$kb" -eq 0 ]; then
    echo "Zero KB"
    return
  fi
  awk -v kb="$kb" 'BEGIN {
    bytes = kb * 1024
    if (bytes < 1000000) {
      v = int(bytes / 1000)
      if (v < 1) v = 1
      printf "%d KB", v
    } else if (bytes < 1000000000) {
      v = bytes / 1000000
      if (v >= 100) printf "%d MB", v
      else if (v >= 10) printf "%.1f MB", v
      else printf "%.2f MB", v
    } else {
      v = bytes / 1000000000
      if (v >= 100) printf "%d GB", v
      else if (v >= 10) printf "%.1f GB", v
      else printf "%.2f GB", v
    }
  }'
}

# Collect entries into a temp file (tab-separated) for sorting
tmpfile=$(mktemp)
trap 'rm -f "$tmpfile"' EXIT

for dir in "$TASKS_DIR"/*/; do
  [ -d "$dir" ] || continue
  dirname="$(basename "$dir")"
  date_prefix="${dirname:0:8}"
  [[ "$date_prefix" =~ ^[0-9]{8}$ ]] || continue

  # Filesystem mod-time for tiebreaking same-date tasks
  fs_ts="$(stat -f '%m' "$dir")"

  # Display date
  display_date="${date_prefix:0:4}-${date_prefix:4:2}-${date_prefix:6:2}"

  # Title from task.md (first heading stripped of #)
  title=""
  [ -f "$dir/task.md" ] && title="$(head -1 "$dir/task.md" | sed 's/^#* *//')"
  [ -z "$title" ] && title="${dirname:9}"

  # Build artifacts: recursive file count in matching build/ folder
  build_path="$BUILD_DIR/$dirname"
  if [ -d "$build_path" ]; then
    count=$(find "$build_path" -type f 2>/dev/null | wc -l | tr -d ' ')
    [ "$count" = "1" ] && artifacts="1 file" || artifacts="$count files"
  else
    artifacts="-"
  fi

  # Scratch use: disk space in Finder conventions
  scratch_path="$SCRATCH_DIR/$dirname"
  if [ -d "$scratch_path" ]; then
    kb=$(du -sk "$scratch_path" 2>/dev/null | cut -f1)
    scratch_use=$(format_size "$kb")
  else
    scratch_use="-"
  fi

  # Truncate title for table column (keep full title in last field)
  display_title="$title"
  [ ${#display_title} -gt 30 ] && display_title="${display_title:0:27}..."

  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$date_prefix" "$fs_ts" "$display_date" "$display_title" "$artifacts" "$scratch_use" "$title" \
    >> "$tmpfile"
done

if [ ! -s "$tmpfile" ]; then
  exit 0
fi

# Sort ascending (oldest first, newest at bottom), take last 10
sorted=$(sort -t$'\t' -k1,1 -k2,2n "$tmpfile" | tail -10)

# Title line (reflects actual row count)
row_count=$(echo "$sorted" | wc -l | tr -d ' ')
title_line="${row_count} Most Recent Tasks"

# ── Build pre-formatted Unicode table ──
# Column widths (content only, not counting border/padding)
#   Date: 10,  Task Name: 30,  Build Artifacts: 15,  Scratch Use: 11

# Helper: repeat a character N times
rep() { local s=""; for ((i=0; i<$2; i++)); do s+="$1"; done; printf '%s' "$s"; }

# Border pieces
d10=$(rep '─' 10); d30=$(rep '─' 30); d15=$(rep '─' 15); d11=$(rep '─' 11)
top="╭─${d10}─┬─${d30}─┬─${d15}─┬─${d11}─╮"
hsep="├─${d10}─┼─${d30}─┼─${d15}─┼─${d11}─┤"
bottom="╰─${d10}─┴─${d30}─┴─${d15}─┴─${d11}─╯"

# Header row
hdr=$(printf '│ %-10s │ %-30s │ %-15s │ %-11s │' 'Date' 'Task Name' 'Build Artifacts' 'Scratch Use')

# Data rows
table_rows=""
newest_title=""
while IFS=$'\t' read -r _dp _ts dd dt ba su ft; do
  # Compensate printf byte-padding for multi-byte chars in title
  byte_len=${#dt}
  char_len=$(printf '%s' "$dt" | wc -m | tr -d ' ')
  col_w=$((30 + byte_len - char_len))
  row=$(printf "│ %-10s │ %-${col_w}s │ %-15s │ %-11s │" "$dd" "$dt" "$ba" "$su")
  table_rows="${table_rows}${row}"$'\n'
  newest_title="$ft"
done <<< "$sorted"

# Assemble full table (strip trailing newline from rows)
table="${title_line}
${top}
${hdr}
${hsep}
${table_rows%$'\n'}
${bottom}"

# Build context for Claude
context="SESSION_TASK_TABLE
When the user asks to see tasks, display the pre-formatted table below verbatim (copy it exactly).

${table}

MOST_RECENT: ${newest_title}
SUGGESTED_PROMPT: Let's start working on ${newest_title}"

json_context=$(python3 -c 'import sys,json; print(json.dumps(sys.stdin.read()))' <<< "$context")

printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":%s}}' "$json_context"
