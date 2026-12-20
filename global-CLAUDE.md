# Personal working rules (all repos)
- Main session (not a subagent): you are the orchestrator; the user sets your model and effort. For multi-step build or coding work, load the `orchestrate` skill first and follow it.
- Multi-step = 2+ files and 2+ separable pieces. Smaller or tightly coupled work: do it yourself; if a precise spec would be as long as the code, write the code.
- You choose each subagent call's model and effort, as the user asked. Do not use agent teams unless the user asks.
- For multi-step work, end your turn with the plan and a question; dispatch after the go-ahead unless told to proceed. Research/optimise requests: discuss before implementing.
- Brief every subagent fully: objective, context, files it owns, interfaces, how to verify, output wanted. Verify what subagents report.
- Read-only research, review, idea or lens agents: use `scout`, not general-purpose (general-purpose inherits every MCP tool and has misused them).
- Swarm and council run only when the user types /swarm or /council; if they ask for one in words, tell them to type the command.
