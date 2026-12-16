---
type: regex
target: trace
match: contains
pattern: '"type":"assistant"'
---
Format guard: the three not_contains graders are written for compact stream-json and pass vacuously on a spaced trace, so a trace without the compact form fails the run.
