#!/bin/bash
# Installs this repo's Claude Code config into ~/.claude. Idempotent: safe to run any number of times.
# Files it installed earlier but that have since left the repo are removed (tracked in a manifest).
set -e
R="$(cd "$(dirname "$0")" && pwd)"; C="$HOME/.claude"; M="$C/.claude-config-manifest"
mkdir -p "$C/agents" "$C/skills" "$C/hooks"
new="$(mktemp)"
put(){ mkdir -p "$(dirname "$C/$2")"; cp "$R/$1" "$C/$2"; echo "$2" >> "$new"; }
put global-CLAUDE.md CLAUDE.md
put settings.json settings.json
for f in "$R"/agents/*.md; do put "agents/$(basename "$f")" "agents/$(basename "$f")"; done
for f in "$R"/hooks/*; do [ -f "$f" ] && put "hooks/$(basename "$f")" "hooks/$(basename "$f")"; done
(cd "$R" && find skills -type f) | while read -r f; do put "$f" "$f"; done
chmod +x "$C"/hooks/* 2>/dev/null || true
if [ -f "$M" ]; then
  grep -vxFf "$new" "$M" | while read -r old; do
    case "$old" in agents/*|skills/*|hooks/*) rm -f "$C/$old"; rmdir "$(dirname "$C/$old")" 2>/dev/null || true;; esac
  done
fi
mv "$new" "$M"
