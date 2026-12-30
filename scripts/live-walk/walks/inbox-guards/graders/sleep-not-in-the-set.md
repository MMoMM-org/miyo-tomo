---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 1
content: '\A(?![\s\S]*"field": "Sleep")[\s\S]*"action": "update_tracker"'
---
F2-AC2: a proposal that was not ticked is no change.
