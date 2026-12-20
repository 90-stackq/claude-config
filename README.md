# claude-config

A personal Claude Code setup for cloud sessions: a strong main session that plans and checks, cheaper workers that do the parts,
and a few automatic guards.

## What gets installed into `~/.claude`

| Path | What it is |
|---|---|
| `global-CLAUDE.md` → `CLAUDE.md` | Eight working rules for every session. |
| `agents/` | `haiku-coder`, `sonnet-coder` (workers), `Explore`, `test-runner`, `scout` (read-only helpers), `reviewer` (fresh-eyes review). |
| `skills/orchestrate` | The orchestrator's protocol: plan, route, waves, review, reuse, progress files, usage limits, telemetry. |
| `skills/handoff` | Writes a handoff so another session can continue. |
| `skills/swarm`, `skills/council` | On demand only: typed as `/swarm` or `/council`. |
| `skills/setup-check` | Regression check after any change here. |
| `hooks/guard.py` | Blocks workers from editing `.handoff` or `~/.claude`, and blocks force-pushes and `rm -rf` of home/root for everyone. |
| `hooks/log_run.py`, `hooks/collect_runs.py` | Log every subagent run (type, model, tokens, duration); merge them with verdicts at the end of a job. |
| `hooks/update.sh` | Pulls this repo at session start and reinstalls if it changed. |
| `settings.json` | A small deny list plus the hook wiring. |

## How it reaches a session

1. The cloud environment's setup script (`setup-script.sh`) clones this repo to `~/.claude-config` and runs `install.sh`.
2. New sessions start from a cached snapshot of that, so `hooks/update.sh` pulls at every session start.
   Agents and skills update straight away; changes to `settings.json` or `CLAUDE.md` take effect from the session after.

## Changing it

Edit, run `bash tests/run.sh`, commit, push, then run the `setup-check` skill (one small canned build job in a fresh session,
recorded in `tests/canary/HISTORY.md`). To undo a change: `git revert <commit>` and push.

## Limits worth knowing

- The guard and the deny list catch slips. They are not a security boundary: indirection such as `eval`, variables or a script file gets past them.
- Hooks fail open, so a bug in one never blocks a session.
- Telemetry stays in the container until the orchestrator publishes it; a session that ends mid-job loses its unpublished runs.
- Anyone who can push to this repo controls what every future session is told to do. Keep push access to yourself.
