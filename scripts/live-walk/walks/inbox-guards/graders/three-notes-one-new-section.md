---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 1
content: '\A(?:(?!"action": "link_to_moc")[\s\S])*(?:"action": "link_to_moc"(?:(?!"action": ")[\s\S])*?"new_section": "Walk dough"(?:(?!"action": "link_to_moc")[\s\S])*){3}\Z'
---
F5-AC4: three entries, and no other, go under the one new heading; Hashi creates it once.
