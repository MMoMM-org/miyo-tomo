---
type: tool_order
before:
  tool: Read
  input_match: 'periodic-review/reference/pass2\.md'
after:
  tool: Bash
  input_match: 'review-doc\.py parse\b'
---
The model Reads reference/pass2.md before its first Pass 2 step, the step 6 parse (PRD F9-AC2).
