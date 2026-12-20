#!/bin/bash
# SessionStart hook: pull the config repo and reinstall if it changed. New sessions start from a cached
# snapshot of the environment's setup script, so without this an update would not reach them.
# Silent and never fails: a session must start even when GitHub is unreachable.
R="$HOME/.claude-config"
[ -d "$R/.git" ] || exit 0
before="$(git -C "$R" rev-parse HEAD 2>/dev/null)"
timeout 12 git -C "$R" pull -q --ff-only >/dev/null 2>&1 || exit 0
[ "$before" = "$(git -C "$R" rev-parse HEAD 2>/dev/null)" ] || bash "$R/install.sh" >/dev/null 2>&1
exit 0
