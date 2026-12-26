---
type: regex
target: trace
match: not_contains
pattern: '"result":"[^\n]*<%[^\n]*\d\s+Deliver\s*·'
---
Deliver is never offered for a text that shows Templater syntax: either stage refused it or the draft is clean.
