---
name: council
disable-model-invocation: true
description: Convene a council of models (Haiku, Sonnet, Opus; Fable for a full council) to independently answer, debate and converge on a question. Use only when the user asks for the council.
---
1 Frame the question and needed context in one brief. Members: scout subagents with model haiku, sonnet, opus (+ fable only if the user says full council), effort high.
2 Round 1: launch all members in one message with run_in_background; each answers independently: position, reasoning, confidence, biggest risk (max ~400 words). Note each ID.
3 Round 2: SendMessage each member the others' answers unattributed (Member A/B/C); each critiques them and revises. Round 3 only if no two members agree; never more than 3.
4 Chair (you) reports: consensus, real disagreements and why, your recommendation, notable minority views, and which model said what at the end. Then log the runs (orchestrate step 9).
