---
type: regex
turn: 2
target: trace
match: contains
pattern: '"result":"(?=(?:[^"\\]|\\.)* (?:the|you)\b)(?=(?:[^"\\]|\\.)* (?:is|are|and|to|in)\b)(?!(?:[^"\\]|\\.)* (?:der|das|den|dem|und|ist|nicht|du|ihn)\b)'
---
The delivery report is in English, the language of the request, although the note is German (F3-AC9): its reply text holds " the" or " you" and an English function word, and no lowercase German function word. `(?:[^"\\]|\\.)*` stays inside the result string, so keys after the text cannot match; words follow a space because a word after an escaped newline (`\nThe`) has no word boundary.
