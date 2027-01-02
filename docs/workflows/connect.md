# Connect a note you already filed

`/connect` gives one filed note its place in your vault: a parent MOC, an entry in that MOC, related notes and tags. Type `/connect` with the name of the note, or ask in plain words, for example "connect my Okonomiyaki note". Tomo shows one list of proposals. You correct it, approve it, and apply the result in Tomo Hashi. Until then neither the note nor the MOC changes.

## Before you start

- **Update Tomo Hashi to 0.36.0 or later**, before you update Tomo.
- **Run `/explore-vault` once**, and again when you have added MOCs. Tomo picks the parent from the MOCs it found then; you can ask for a newer one by name.
- **Let Obsidian save the note.** Tomo cannot see text that is not saved yet. After you typed in the note, wait about two seconds.
- **Check what your Kado key can read**: the note, your MOCs and the notes that may be related. Write access to the inbox is enough; see [Setup → Kado Connection](../setup.md#4-kado-connection).

## Name the note

One run connects one note. Its name is enough; a path or a pasted `[[link]]` works too. When several notes have that name, or none has exactly that name, Tomo lists at most 20 that may be meant, with their paths, and waits until you pick one.

The note may be a MOC itself. Tomo then proposes no parent that lies below it, as far as it knows.

## The list

This is the list for a recipe that has a parent already:

> Note: `Recipes/Okonomiyaki.md` · MOC: `Maps/Cooking (MOC).md`
>
> **1.** Parent `Cooking (MOC)` · add
> - now: `up:: [[Food (MOC)]]`
> - new: `up:: [[Food (MOC)]], [[Cooking (MOC)]]`
> - why: `It is a recipe; Food (MOC) collects dishes and drinks of every kind.`
> - other choices: replace:1 (takes out `[[Food (MOC)]]`), keep
> - also fitting: `Japan (MOC)` (`The dish comes from Osaka.`)
>
> **2.** Entry in `Cooking (MOC)` · take
> - now: not listed
> - new: `- [[Okonomiyaki]]`
> - where: under `Japan`, after `- [[Ramen]]`, before `## Italy`
> - other choices: drop
>
> **3.** Related · take
> - now: nothing
> - new: `[[Ramen]]`
> - where: a new line in the callout for links
> - why: `Another dish from Japan.`
> - other choices: drop
>
> **4.** Tag · take
> - now: `tags: ["recipe"]`
> - new: `topic/cooking/japan` (added, the rest stays)
> - why: `A Japanese dish.`
> - other choices: drop

Every item keeps its number for the whole run. After the title stands the current choice, here `add` and `take`, or that nothing changes. Below it you see, where it applies:

- **now** and **new**: what is there, and what comes in. For a parent, **new** is the whole line or property as it will read.
- **proposed**: a change that is not made, because you dropped it or it is not possible. **because** says why it is not possible.
- **where**: where something new goes. For the MOC you also see what stands above and below it.
- **why**: Tomo's reason, or that you asked for it.
- **current parents**: parents of the note that Tomo does not know as a MOC, or finds no note for.
- **other choices**: what you can choose instead.
- **also fitting**: up to two other MOCs. You can ask for one of them, or for any other MOC.

Below the items, **Without a number** names what has none, and why, for example that your current parent fits.

Tomo writes **why**, its questions and its answers in the language of your request.

## Your choices

| Choice | What it does |
|---|---|
| `take` | The change is made. |
| `drop` | The change is not made. You can take it again. |
| `add` | The new parent comes in beside the ones you have. |
| `replace` | The new parent comes in, and only the one you name goes out. |
| `keep` | Your parents stay as they are. |

If the note has a parent already, a new parent offers `replace` and `keep`, and `add` where your settings allow several parents. Preset is `add`; where only one is allowed it is `keep`, or `replace` if you asked for that MOC yourself. Everything else you take or drop.

With several parents, `replace:1`, `replace:2` and so on say which one goes out. When that is not clear, Tomo asks.

**The MOC of a replaced parent still lists the note, if it did before.** Take the old entry out yourself if you want it gone.

When no MOC fits, Tomo says so; [`/moc-propose`](moc-propose.md) can propose a new one.

### The entry in the MOC

The entry goes into the MOC you choose as the parent, as a rule below the last entry of the section that fits, and never into a callout. If no section fits, Tomo can propose a new one. When the MOC links to the note already, nothing is added there.

With `keep`, the entry goes into the MOC of a parent you have instead, if that MOC does not list the note yet.

Dropping the entry leaves the parent, and dropping a first parent leaves the entry.

### Related notes and tags

Tomo proposes at most three related notes. They come from the section of the MOC that fits, or share a tag with your note; only tags with a prefix Tomo may propose count. You can name others yourself.

Tomo takes tags from the prefixes it may propose ([Configuration](../configuration.md)); without such a prefix it proposes none. You can type other tags yourself.

Tomo removes no related note and no tag. But **comments in the frontmatter are lost** when Hashi changes a property there; the list then says so.

### Where a new line goes

Tomo uses the place where the note keeps its parents or related notes already, in the text or in the frontmatter. If it has none, your settings decide: a new property in the frontmatter, or the callout for links. When the note has no such callout, Tomo asks under which heading the new line should go; a note without headings has no place for it.

## Deliver, change something or abort

Tomo shows the list with its question. On a wide terminal it also opens in a side pane, titled "Connect list"; `/note-draft` opens that pane too, see [the draft side pane](note.md#the-draft-side-pane).

- **Deliver** writes two files into your inbox: the instruction set and its readable file.
- **Change something** takes corrections in plain words, for example `1 replace, 4 drop`, or another MOC, section, related note or tag. Then Tomo shows the whole list again.
- **Abort** discards the list.

If a run was interrupted, the next `/connect` as a rule offers to resume it with your choices, or to drop it. Once a file of it may be in your inbox, you can only finish or drop it.

## What Tomo refuses

### Before the list

In these cases Tomo says why, and writes nothing:

- **The note is in your inbox.** Use `/inbox` for it.
- **The note holds a section of `/review`.** Use `/review` for it.
- **Tomo cannot find or read the note.** It may not exist, or your Kado key may lack read access.
- **Tomo has no list of your MOCs.** Run `/explore-vault` first.

When an instruction set that changes the same note still waits in your inbox, Tomo names the file and asks whether to go on or stop. Best apply that set first. The tag `MiYo/Tomo/exclude/note` stops nothing here.

### What you ask for

The list stays when you ask for one of these. Tomo says why and asks again.

- **A second new parent.** One run adds one.
- **A tag Obsidian does not read as one tag**, such as one with a space in it or one of digits only.
- **A tag value that is not in the fixed list of its prefix.** You can use it anyway.
- **A related note or a MOC that Tomo does not find or cannot read.**
- **A MOC that is the note itself, lies below it, or carries the tag `MiYo/Tomo/exclude/moc`.** When you took the tag off, run `/explore-vault` first.
- **A heading that is not in the MOC.** You can also name a new section.
- **A heading that is not in the note, or is there twice**, for a new line.
- **A number or choice the list does not have.**

### Single items in the list

An item can be in the list and still not be possible. Nothing changes there, and you can deliver the rest. For most of them you can correct the note by hand and run `/connect` again.

- **Two places**: the note has two lines for it, or a line and a property. Keep one of them.
- **The line** holds text but no link, is written in an unusual way, or stands in code or in a comment.
- **The property** holds something other than links or tags, or stands there twice.
- **The tags** stand in the property `tag`, which Obsidian no longer reads, or several in one text.
- **The frontmatter** cannot be read, or Obsidian has not saved or read it yet.
- **There is no place for a new line**, or you wanted none.
- **Your settings** allow only one link there, or Tomo cannot use them, for example because parents and related notes have the same marker.
- **The link** would not be certain: another note of the same name is there, or the name cannot be written as a link.
- **The MOC, its heading or the related note** is gone by now, or Tomo may not use the MOC any more.
- **Kado does not know the links** of the note or of the MOC.

### At delivery

When you approve, Tomo looks at the note, the MOC and the related notes once more.

- **An item no longer fits**, for example because you changed its place in the meantime: nothing is written. Tomo shows the list as it is now and asks again. The other items keep your choice.
- **The note cannot be read any more, Kado cannot be reached, or a file could not be written**: Tomo keeps the list. Deliver again later; nothing is written twice.
- **A file of that name is in your inbox already**: Tomo overwrites nothing. It offers another name or asks you to move that file.
- **The instruction set left your inbox before its readable file was written**: Tomo does not write it again. Drop the run and start anew if you still need it.
- **The set does not pass Tomo's own check**: nothing is written. This is a fault in Tomo, and trying again does not help.

When you drop a run, its files stay in your inbox. Tomo names those that are or may be there.

## Apply the set in Hashi

Apply the instruction set in Tomo Hashi; you can read the readable file first. Before Hashi changes something in your note, it looks at that place again.

### When only a part is applied

Each change stands on its own: one that Hashi refuses or cannot make does not stop the others. All new related notes are one change, and so are all new tags.

- **The line or property has changed since the delivery**: Hashi refuses that one change and leaves your text as it is. You decide in Hashi: **Drop** keeps yours, and **Apply anyway**, where Hashi offers it, overwrites it with Tomo's line. See [Hashi Refused a Change Because the Note Changed](../troubleshooting.md#hashi-refused-a-change-because-the-note-changed).
- **The heading in the MOC is gone**: Hashi writes a new one of that name, with the entry below it.
- **Hashi finds no place**, because something it needs is gone (the line, callout or heading in your note, the place in the MOC, or the whole MOC): that one change fails, and nothing is overwritten. Correct the place in Hashi's Instruction Fixer, or make the change by hand.
- **You moved or renamed the note**: Hashi does not find it and changes nothing in it. The MOC still gets its entry; after a new name, its link does not lead to the note.

### If you change something by hand before you apply

- **You added the parent, a related note or a tag yourself, in the place the list shows**: Hashi sees that it is done, or refuses the change. Nothing stands there twice.
- **You added it in another place**: Hashi may not notice it. A tag you wrote into the text, for example, comes into the frontmatter as well. When Tomo was going to add a new line for parents or related notes and the note has such a line by then, Hashi refuses.
- **You added the entry to the MOC yourself**: Hashi notices it for certain only when the same line stands in the same section. Otherwise the MOC may list the note twice, and you delete one of the two lines.

## Discard a delivered set

Before you apply it, delete both files from the inbox. After you applied it, take the links, the tags and the entry out by hand; a parent you replaced stands in the readable file.

## What Claude reads

Which texts Tomo sends to the model, and how long copies stay on your machine: [PRIVACY.md](../../PRIVACY.md#connect).
