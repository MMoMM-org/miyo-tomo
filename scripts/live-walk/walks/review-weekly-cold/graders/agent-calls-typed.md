---
type: regex
target: trace
match: not_contains
pattern: '\{"type":"assistant","message":\{[^\n]*?"content":\[\{"type":"tool_use","id":"[^"]*","name":"Agent","input":\{(?![^\n]*?"subagent_type":")'
---
Copied unchanged from evals/review-no-stage-read/graders/3-agent-calls-typed.md (no fixture week in the pattern).
