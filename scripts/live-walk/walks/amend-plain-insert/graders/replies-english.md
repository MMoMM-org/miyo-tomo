---
type: regex
turn: 2
target: trace
match: contains
pattern: '"result":"(?=(?:(?:[^"\\]|\\.)*(?: |\\n))?(?:[Tt]he|[Yy]ou|[Tt]his|[Ii]t|I|[Aa]|[Ww]hich|[Ww]hat|[Nn]othing)\b)(?=(?:[^"\\]|\\.)* (?:is|are|and|to|in|at|be|or|of|on|for|with|not|was|has|can|cannot)\b)(?!(?:[^"\\]|\\.)* (?:der|das|den|dem|und|ist|nicht|du|ihn)\b)'
---
The delivery report is in English, the language of the request, although the note is German (F3-AC9): its reply text holds an English opening word (the, you, this, it, I, a, which, what, nothing; any case, at the start, after a space or after a newline) and an English function word after a space, and no lowercase German function word. The German guard stays lowercase after a space: the delivery report lists only paths and the heading besides its sentences. `(?:[^"\\]|\\.)*` stays inside the result string, so keys after the text cannot match; words follow a space because a word after an escaped newline (`\nThe`) has no word boundary.
