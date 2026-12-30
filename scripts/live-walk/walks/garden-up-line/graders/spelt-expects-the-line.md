---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 1
content: '\{(?=[^{}]*"action": "add_relationship")(?=[^{}]*"target_moc_path": "Atlas/202 Notes/Walk/Notes/Walk Spelt\.md")(?=[^{}]*"line": "up:: \[\[Walk Bread \(MOC\)\]\]")(?=[^{}]*"expected_line": "up:: \[\[Walk Grains \(MOC\)\]\]")[^{}]*\}'
---
F1: the set replaces the up:: line of Walk Spelt and says which line it read.
