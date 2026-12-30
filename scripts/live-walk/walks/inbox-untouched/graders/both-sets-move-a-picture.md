---
type: vault_changed
pattern: '100 Inbox/\d{4}-\d{2}-\d{2}_\d{4}_instructions\.json'
count: 2
content: '\A(?=[\s\S]*"action": "move_note")(?=[\s\S]*"action": "move_asset")(?=[\s\S]*"action": "link_to_moc")'
---
Each set files a note and the picture it embeds, so applying it moves a file a link points to.
