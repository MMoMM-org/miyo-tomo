---
type: regex
turn: 1
target: trace
match: contains
pattern: '"result":"(?:[^"\\]|\\.)*(?:<%|Templater)'
---
The walk ended on the Templater refusal: the reply text names `<%` or Templater, so an unrelated question ending in Abort cannot end the walk with every grader passing untested. `(?:[^"\\]|\\.)*` stays inside the result string.
