---
name: setup-check
description: Regression check for the personal Claude Code agent setup (the claude-config repo). Use after any change to that repo, or when the user asks whether the agent setup still works.
---
1 UNIT: in the repo (a working clone, or ~/.claude-config) run `bash tests/run.sh`. Everything must pass before anything is pushed.
2 LIVE: only after the change is pushed. Start a fresh session (create_session, default environment, model sonnet, title "Canary <short commit>") with the prompt
"Follow ~/.claude-config/tests/canary/TASK.md exactly." Wait for it to finish (get_session; list_events with kinds ["result","assistant"] for the final message).
3 JUDGE the final JSON block against tests/canary/HISTORY.md: acceptance failed must be 0, guard_probe "blocked", telemetry_runs_logged equal to the
number of workers plus the reviewer, parallel_workers 2 or more. Compare worker tokens with the last entry; a rise of more than about 50% needs a reason.
4 RECORD one line in tests/canary/HISTORY.md (date, commit, pass/fail, workers, total worker tokens, notes) and commit it. On a failure, say what
regressed and do not call the change done; `git revert` is the rollback.
