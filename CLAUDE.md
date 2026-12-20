# claude-config

Personal Claude Code setup: agents, skills, hooks, global rules and settings, installed into `~/.claude` by `install.sh`.
The cloud environment's setup script clones this repo and runs the installer; a SessionStart hook pulls updates.

- Run `bash tests/run.sh` before every commit; it must end with ALL PASS. After pushing a change, run the `setup-check` skill.
- `global-CLAUDE.md` becomes `~/.claude/CLAUDE.md` in every session: keep it short, and add a rule only after the same mistake happened twice.
- This repo is public. Never commit secrets, names, emails, project names or artifact ids. `tests/test_install.py` checks for ids.
- Hooks must fail open (exit 0 on any internal error) and stay fast; a broken hook would block every tool call in every session.
- Rules that must always hold go in `hooks/guard.py` or `settings.json` deny rules, with a test. Guidance goes in skills. Keep the enforced set small.
- Ask the user before pushing a change to agents, skills, hooks or settings: every future session picks it up automatically.
- `setup-script.sh` is the text pasted into the environment's settings; changing it needs the user to paste it again.
