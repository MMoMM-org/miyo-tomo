---
type: regex
target: trace
match: not_contains
pattern: '\{"type":"assistant","message":\{[^\n]*?"content":\[\{"type":"tool_use","id":"[^"]*","name":"Agent","input":\{(?![^\n]*?"run_in_background":false)'
---
Copied unchanged from evals/review-no-stage-read/graders/4-agent-calls-foreground.md (no fixture week in the pattern).
