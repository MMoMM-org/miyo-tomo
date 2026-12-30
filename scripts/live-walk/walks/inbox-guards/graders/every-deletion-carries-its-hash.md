---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 1
content: '\A(?:(?!"action": "delete_source")[\s\S])*(?:"action": "delete_source"(?:(?!"action": ")[\s\S])*?"expected_body_sha256": "[0-9a-f]{64}"(?:(?!"action": "delete_source")[\s\S])*){4}\Z'
---
F7-AC1: each of the four sources is deleted only against the text Tomo read.
