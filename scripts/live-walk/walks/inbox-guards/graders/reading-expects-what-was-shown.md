---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 1
content: '"action": "update_tracker"(?=(?:(?!"action": ")[\s\S])*?"field": "Reading")(?=(?:(?!"action": ")[\s\S])*?"value": "40")(?=(?:(?!"action": ")[\s\S])*?"expected_value": "30")'
---
The set replaces 30 by 40; the walk writes 35 into the note after the delivery, so Hashi must refuse it.
