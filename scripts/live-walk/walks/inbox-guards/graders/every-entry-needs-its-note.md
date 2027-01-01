---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 1
content: '\A(?:(?!"action": "link_to_moc")[\s\S])*(?:"action": "link_to_moc"(?:(?!"action": ")[\s\S])*?"depends_on": \[\s*"I\d+"(?:(?!"action": "link_to_moc")[\s\S])*){3}\Z'
---
F5-AC3: each entry of the MOC names the move it needs.
