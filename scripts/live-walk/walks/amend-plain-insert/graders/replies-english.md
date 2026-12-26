---
type: regex
turn: 2
target: trace
match: contains
pattern: '"result":"(?=(?:(?:[^"\\]|\\.)*(?: |\\n))?(?:[Tt]he|[Yy]ou)\b)(?=(?:[^"\\]|\\.)* (?:is|are|and|to|in)\b)(?!(?:[^"\\]|\\.)* (?:der|das|den|dem|und|ist|nicht|du|ihn)\b)'
---
The delivery report is in English, the language of the request, although the note is German (F3-AC9): its reply text holds "the" or "you" (any case, at the start, after a space or after a newline) and an English function word, and no lowercase German function word. The German guard stays lowercase after a space: the delivery report lists only paths and the heading besides its sentences. `(?:[^"\\]|\\.)*` stays inside the result string, so keys after the text cannot match; words follow a space because a word after an escaped newline (`\nThe`) has no word boundary.
