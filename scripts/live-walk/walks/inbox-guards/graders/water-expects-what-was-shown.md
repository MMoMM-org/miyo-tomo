---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 1
content: '"action": "update_tracker"(?=(?:(?!"action": ")[\s\S])*?"field": "Water")(?=(?:(?!"action": ")[\s\S])*?"value": "5")(?=(?:(?!"action": ")[\s\S])*?"expected_value": "3")'
---
The set replaces 3 by 5 and says so.
