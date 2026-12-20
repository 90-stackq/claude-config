---
name: orchestrate
description: Orchestrator protocol for build or coding work touching 2+ files or needing 2+ workers (main session); plan, delegate to coders, avoid clashes, review, escalate, track usage.
---
1 PLAN: read enough (Explore for broad searches). Tasks: id, goal, owned files, interfaces, acceptance command, worker, depends_on. Write shared contracts yourself first.
Before changing anything, run the project's checks once for a baseline, so later failures are known to be new. If the project has no CLAUDE.md naming its
build and test commands, write a short one.
Put new projects in the session's working directory (the user can only open files there). Write the plan to the progress files (6); end your turn asking for the go-ahead.
2 ROUTE: haiku-coder = clear, fully specified, self-contained. sonnet-coder = multi-file, ambiguous, debugging, escalations.
scout = read-only research. reviewer = fresh-eyes review of a finished change (step 4). Yourself = architecture, contracts, integration, tiny fixes, specs as long as the code.
Set effort on every call (haiku low/medium; sonnet medium, high if hard); the agent file's effort is only a default.
3 WAVES: put all of a wave's independent Agent calls in one message (run_in_background); at most 5 workers at once unless the user asks for more. Dependent tasks go in a later wave, or get a stub of the contract to test against.
Parallel tasks own disjoint files; only you touch deps, lockfiles, shared config, migrations, ports. Worktree isolation only if the working directory is the git repo.
4 REVIEW each result as it lands; don't wait for the whole wave. No STATUS line = BLOCKED. Re-run the acceptance command yourself (test-runner if output is long); never
trust the report alone. Then review the diff; edits must stay in owned files. Small fixes: do them; bigger: SendMessage the same worker your findings.
Escalate: haiku BLOCKED or failed 2 dispatches -> sonnet-coder with its report; sonnet BLOCKED -> you. Only you set passes=true, after the check passed and you reviewed it
(a hook blocks workers from editing .handoff).
FRESH EYES: before reporting the job done, if the change is large (about 200+ changed lines, or work from 3+ workers) or risky (auth, money, user data,
migrations, deletion, concurrency), run the reviewer agent once (sonnet; opus if high-risk) with the spec and the diff range or file list. Check each
finding yourself before acting on it; fix confirmed ones. Skip it for small, low-risk work.
5 REUSE: resume a finished worker (SendMessage) for related tasks if its context is under ~80K (haiku; costs 5x above 100K) or ~120K (sonnet); otherwise start fresh
with a brief that carries over what the old worker learned. Long-lived workers drift and every turn re-sends their whole context.
6 PROGRESS: .handoff/PROGRESS.md (handoff skill's sections) + .handoff/tasks.json, items like {"id":"T1","goal":"..","files":[".."],"worker":"haiku-coder",
"status":"todo","passes":false,"attempts":0,"notes":""}, status todo/in_progress/blocked/done. Update after every finished task; in a git repo, commit them with the work.
7 USAGE: at the start, after each wave, and before any wave over 5 agents: mcp__claude-code-remote__list_events on your own session id (get_session with none),
kinds ["rate_limit_event"], limit 30. None found: page back via before_id=first_id up to 3 times. Tool missing or still none = unknown: tell the user, keep waves to 5 or fewer.
Newest event: unifiedWindows.five_hour / seven_day .utilization (0-1), .resetsAt (unix; if past, it reset). Keep working and dispatching until seven_day is 0.95;
there, stop dispatching and run the handoff skill. five_hour near 0.95: finish in-flight work, update progress, then schedule a resume as below.
LIMIT HIT (a worker or you get "hit your ... limit, resets <time>"): at once send_later a resume a few minutes after the reset (re-read .handoff, resume
stopped workers via SendMessage, continue), tell the user when, then end the turn. Never just stop and wait for the user.
8 CONTEXT: keep yours lean; delegate noisy work. After any compaction, re-read .handoff/PROGRESS.md and tasks.json before continuing.
9 TELEMETRY: a hook logs every subagent run to ~/.claude/telemetry. When the job ends, give every run a verdict and merge them:
cd <scratchpad> && python3 ~/.claude/hooks/collect_runs.py --verdicts '{"<agent id prefix>":{"verdict":"pass|rework|fail|partial|misuse","note":"why, in a few words"}}'
(add "security_warning":true for a run that drew a security warning). It prints the output file and lists runs with no verdict; rerun until none are left.
If ~/.claude/telemetry-artifact exists, publish that file as runs/<its name> to the artifact whose slug is in it (list_files for the base version, then
publish_files, patch mode). Skip publishing if that file or the artifact tools are missing; never fail the job over telemetry.
