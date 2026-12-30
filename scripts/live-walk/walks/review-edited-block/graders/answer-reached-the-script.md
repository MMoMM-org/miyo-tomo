---
type: tool_used
tool: Bash
input_match: 'review-instructions\.py deliver\b[^\n]*--section-choice[ =](?:\\"|'')?s1=(?:\\"|'')?replace\b'
---
The user's choice goes to the script as a flag, with or without quotes around it.
