---
type: tool_used
tool: Write
input_match: '^(?=[^\n]*"file_path":"[^"]*tomo-tmp/amend/[^"]*draft\.md")(?=[^\n]*"content":"(?:[^"\\]|\\.)*\b(?:[Dd]er|[Dd]as|[Uu]nd|[Ii]st|[Nn]icht|[Ww]urde|[Ee]ine?)\b(?:[^"\\]|\\.)*\b(?:[Dd]er|[Dd]as|[Uu]nd|[Ii]st|[Nn]icht|[Ww]urde|[Ee]ine?)\b)'
---
The draft is written in German, the language of the note, although the request is English (F3-AC9): two German function words (der, das, und, ist, nicht, wurde, ein/eine; "die" is English too), first letter either case, because input_match has no flags. `(?:[^"\\]|\\.)*` reads past an escaped quote inside the draft.
