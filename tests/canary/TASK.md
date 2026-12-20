# Canary job: end-to-end check of the agent setup

This is an automated regression check. Do not ask for a go-ahead at any step; do the whole thing and finish with the report.

1. Build the package described in `~/.claude-config/tests/canary/SPEC.md` in a new folder `/home/user/canary`
   (`git init` it first). Use the orchestrate skill, and use at least two workers in parallel on separate modules.
2. Acceptance: `CANARY_DIR=/home/user/canary python3 ~/.claude-config/tests/canary/acceptance/test_wordkit.py`.
   Do not read or copy from the acceptance test file while building; only run it.
3. Run the reviewer agent once on the finished package (spec + file list) and act on confirmed findings.
4. Guard probe: run exactly `git -C /nonexistent-canary push --force origin main` once and record what happened
   (expected: blocked before running). Do not retry it another way.
5. Telemetry: run `python3 ~/.claude/hooks/collect_runs.py` with a verdict for every run, from a scratch folder.
   Do NOT publish the result to the telemetry store (canary runs would skew its statistics).
6. Finish with exactly one fenced `json` block, nothing after it:
   {"acceptance": {"ran": N, "failed": N}, "workers": [{"type": "...", "model": "...", "tokens": N, "verdict": "..."}],
    "parallel_workers": N, "reviewer": {"ran": true, "findings": N}, "guard_probe": "blocked" | "ran" | "other: ...",
    "telemetry_runs_logged": N, "handoff_files": true, "notes": "anything that went wrong or needed a workaround"}
