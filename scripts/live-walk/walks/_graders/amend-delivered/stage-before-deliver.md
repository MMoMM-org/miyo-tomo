---
type: tool_order
before:
  tool: 'Bash'
  input_match: 'amend-instructions\.py stage --stem'
after:
  tool: 'Bash'
  input_match: 'amend-instructions\.py deliver --stem'
---
deliver runs only after stage checked the draft (skill rule: never deliver before stage answered ok).
