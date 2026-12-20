---
name: handoff
description: Write a handoff document so another AI or person can continue the work. Use when the user asks for a handoff, or when usage reaches 0.95 and work must continue elsewhere.
---
Write .handoff/PROGRESS.md (the path the orchestrate skill uses) for a reader without this conversation, maybe another AI: 1 Goal, definition of done.
2 Current state (builds? tests pass?). 3 Done (files, commits). 4 In progress, exactly where each item stands. 5 Remaining tasks in order, how to do and verify each.
6 Decisions, why; rejected approaches. 7 Exact setup/run/build/test commands. 8 Gotchas, open questions. 9 The single next step. Update .handoff/tasks.json if present.
Commit and push if in a git repo with a remote; otherwise send both files with SendUserFile. Also paste sections 5 and 9 into your reply, since the container can be wiped.
Tell the user where the files are and, if usage is the reason, when the limit resets.
