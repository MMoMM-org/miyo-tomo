---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 2
content: '"action": "delete_source"(?=(?:(?!"action": ")[\s\S])*?"source_path": "100 Inbox/Walk (?:Jar|Crumb)\.md")(?=(?:(?!"action": ")[\s\S])*?"expected_body_sha256": "[0-9a-f]{64}")'
---
The deletion of the note that embeds the picture carries its hash: the move must not count as an edit (F5-AC6).
