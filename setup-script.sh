#!/bin/bash
# Personal Claude Code config (agents, skills, hooks, rules) lives in a public repo: history and rollback there.
set -e
R="$HOME/.claude-config"
rm -rf "$R"
git clone -q --depth 1 https://github.com/90-stackq/claude-config "$R"
bash "$R/install.sh"
# Private pointer to the telemetry store (kept out of the public repo).
# echo <artifact-id> > "$HOME/.claude/telemetry-artifact"   (the real id is only in the pasted copy)
