---
name: swarm
disable-model-invocation: true
description: Swarm many cheap Haiku agents (plus one Sonnet wildcard) onto a task, idea or problem in parallel. Use only when the user explicitly asks to swarm something.
---
1 Check usage as in the orchestrate skill's step 7 (load it if needed). Size: default 6-10 Haiku, up to ~15 for big targets; at most 5 if usage is above 0.6 or unknown.
The cap is per user request, not per group: several sub-swarms launched together count as one swarm. Ask before going over it.
2 Split the target into distinct angles or slices so agents don't duplicate. One Sonnet agent (effort high) gets the boldest angle as wildcard. Tell the user the size and angles.
3 Write a shared brief file (context, constraints, output format); give each agent its angle and that path. Launch all in one message with run_in_background:
subagent_type scout, model haiku, effort low/medium (never general-purpose: it carries MCP tools); for code, haiku-coder with each agent owning separate files.
Ideas only unless the user asked for changes.
4 Each brief: its angle, freedom to pursue it as it sees fit, a hard output cap (~300 words or one diff), and "report what you found, what you'd do next".
5 When all land: dedupe, rank, combine the best, note where agents converged. Check key claims before relying on them. Give the user a synthesis, not raw dumps. Then log the runs (orchestrate step 9).
