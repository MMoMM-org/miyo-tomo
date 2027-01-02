# Connect a note you already filed

`/connect` gives one filed note its place in your vault: a parent MOC, an entry in that MOC, related notes and tags. Type `/connect` with the name of the note, or ask in plain words, for example "connect my Okonomiyaki note". Tomo shows one list of proposals. You correct it, approve it, and apply the result in Tomo Hashi. Until then neither the note nor the MOC changes.

## Before you start

- **Update Tomo Hashi to 0.36.0 or later**, before you update Tomo.
- **Run `/explore-vault` once.** Tomo knows your MOCs from it. Run it again when you have added MOCs; until then Tomo proposes none of the new ones as the parent, but you can ask for one by name.
- **Let Obsidian save the note.** Tomo cannot see text that is not saved yet. After you typed in the note, wait about two seconds.
- **Check what your Kado key can read.** Tomo needs the note, your MOCs and the notes that may be related. Write access to the inbox is enough; see [Setup → Kado Connection](../setup.md#4-kado-connection).

## Name the note

One run connects one note. Its name is enough, and a path or a pasted `[[link]]` works too. Without a name, Tomo asks for it.

- When several notes have that name, Tomo lists them with their paths and waits until you pick one.
- When no note has exactly that name, Tomo offers those whose names contain it. It never picks one by itself.

Tomo lists at most 20 notes. When there are more, it says so; a longer name or a folder then helps.

The note may be a MOC itself. Tomo then proposes neither this MOC as the parent nor one that lies below it, as far as the last `/explore-vault` shows the order of your MOCs.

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
> **4.** Related · take
> - now: nothing
> - new: `[[Dashi]]`
> - where: a new line in the callout for links
> - why: `The batter is made with it.`
> - other choices: drop
>
> **5.** Tag · take
> - now: `tags: ["recipe"]`
> - new: `topic/cooking/japan` (added, the rest stays)
> - why: `A Japanese dish.`
> - other choices: drop

Every item has a number, which it keeps for the whole run. After the title stands the current choice, here `add` and `take`, or that nothing changes. Below it you see, where it applies:

- **now**: what the note holds there. For the MOC: whether it lists the note.
- **new**: what comes in. For a parent it is the whole line or property as it will read.
- **proposed**: a change that is not made, because you dropped it or it is not possible.
- **because**: why it is not possible.
- **where**: where something new goes. For the MOC you also see what stands above and below it.
- **why**: Tomo's reason, or that you asked for it.
- **current parents**: parents of the note that Tomo does not know as a MOC, or finds no note for.
- **other choices**: what you can choose instead.
- **also fitting**: up to two other MOCs. Ask for one of them, or for any other MOC, when you like it better.

What has no item stands below the items under **Without a number**, with the reason. For example, your current parent fits, so Tomo proposes no other.

Tomo writes its reasons after **why**, its questions and its answers in the language of your request. The fixed texts of the list are always English. Tomo names a new section in the language of the MOC.

## Your choices

| Choice | What it does |
|---|---|
| `take` | The change is made. |
| `drop` | The change is not made. The item stays in the list as dropped, and you can take it again. |
| `add` | The new parent comes in beside the ones you have. |
| `replace` | The new parent comes in, and the one you name goes out. |
| `keep` | Your parents stay as they are. |

If the note has a parent already, a new parent offers `replace` and `keep`, and `add` where your settings allow several parents. It does not offer `take` and `drop`. Everything else you take or drop. With several parents, `replace:1`, `replace:2` and so on say which one goes out.

### A parent

When the note has a parent already, `add` is preset if your settings allow several parents. If they allow one only, `keep` is preset, or `replace` when you asked for the MOC yourself. When the note has several parents and it is not clear which one goes, Tomo asks.

With `replace`, only that one link goes. The other parents and the text beside them stay.

**The MOC of a replaced parent still lists the note, if it did before.** Tomo does not take the old entry out; do that yourself if you want it gone.

When your current parent fits best, Tomo says so and proposes no other. When no MOC fits, Tomo says that too and points to [`/moc-propose`](moc-propose.md), which can propose a new one. Related notes and tags are still proposed where there are any.

When you ask for another MOC, the entry goes there too, and Tomo picks related notes again. Those you named stay.

Tomo does not propose a MOC whose title begins with a classification number, such as `2600 - Applied Sciences`. You can ask for it.

### The entry in the MOC

The entry goes into the MOC you choose as the parent, into the section that fits, as a rule below its last entry. If no section fits, Tomo can propose a new one, marked as new. The entry never goes into a callout. **where** shows the exact place.

When the MOC links to the note already, nothing is added there.

With `keep`, nothing goes into the new MOC. Instead, the entry goes into the MOC of a parent you have, if that MOC does not list the note yet. It is proposed there even if you dropped it before.

If the note has no parent yet, you can drop the parent and still take the entry. You can also drop the entry alone; the parent stays as you chose it.

### Related notes and tags

One list holds at most three related notes from Tomo. It looks in the section of the MOC that fits, then among notes that share a tag with yours, if Tomo may propose tags of that prefix. A tag that more than 50 notes have does not count. You can name other notes yourself.

Tomo takes tags from the prefixes it may propose ([Configuration](../configuration.md)). You can also type a tag with another prefix, or without one. When a prefix has a fixed list and your value is not in it, Tomo asks once whether to use it anyway. When your settings have no prefix that Tomo may propose, it proposes no tags and says so.

Tomo removes no related note and no tag. What is there stays as it is, and the new ones are added.

**Comments in the frontmatter are lost** when Hashi changes a property there. This comes from Obsidian. The list says so when it applies to your note.

### Where a new line goes

Tomo uses the place where the note keeps its parents or related notes already, in the text or in the frontmatter. If it has none, your settings decide: a property in the frontmatter, or the callout for links if the note has one.

When there is no such place, Tomo asks under which heading the new line should go. You can also say that it should go nowhere: then the parent, or every new related note, is not possible, and the rest stays. If the note has no heading, there is no place for a new line, and the list says so.

## Deliver, change something or abort

Tomo asks for your approval and shows the list with the question. It also opens in a side pane, titled "Connect list", when the terminal is wide enough. While a list waits, `/note-draft` opens the pane too; see [the draft side pane](note.md#the-draft-side-pane).

- **Deliver** writes two files into your inbox: the instruction set and its readable version. The note and the MOC have not changed yet.
- **Change something** takes your corrections in plain words, for example `1 replace, 4 drop`, and shows the whole list again. You can also ask for another MOC, another section, a related note or a tag.
- **Abort** discards the list. Nothing in your vault has changed.

When nothing in the list would change anything, Tomo does not offer Deliver. When the note is connected already, Tomo says so and writes nothing.

If a run was interrupted, the next `/connect` shows it first and offers to resume or drop it. Your choices are kept. What no longer fits is proposed again. A run that had shown no list yet starts again from the beginning. When a file of it may be in your inbox already, Tomo offers to finish or drop it; the list can no longer be changed. A run with damaged files cannot be resumed.

After the delivery Tomo names both files, the note, the MOC and each change.

## What Tomo refuses

### Before the list

In these cases Tomo says why, and writes nothing:

- **The note is in your inbox.** Use `/inbox` for it.
- **The note holds a section of `/review`.** Use `/review` for it.
- **Tomo cannot find or read the note.** It may not exist, or your Kado key may lack read access.
- **Tomo has no list of your MOCs.** Run `/explore-vault` first.

When an instruction set that changes the same note still waits in your inbox, Tomo names the file and asks whether to go on or stop. Best apply that set first. When Tomo cannot read a set in your inbox, it names the file and goes on. The tag `MiYo/Tomo/exclude/note` stops nothing here: it only keeps the note out of [`/moc-propose`](moc-propose.md).

### What you ask for

The list stays when Tomo cannot do what you ask for:

- **A second new parent.** One run adds one. Apply the set, then run `/connect` again.
- **A tag Obsidian does not read as one tag**, such as one with a space in it or one of digits only. Tomo asks for another.
- **A tag value that is not in the fixed list of its prefix.** Tomo asks once whether to use it anyway.
- **A related note that Tomo does not find.** Tomo asks which one you mean.
- **A heading the MOC does not have.** Tomo lists the ones it has; you can also name a new section.
- **A heading the note does not have, or has twice**, for a new line. Tomo asks again.
- **A number or choice the list does not have.** Nothing changes, and Tomo says what was wrong.

Tomo does not use a MOC you ask for when one of these is true. You can name another one.

- Tomo finds no note of that name. It may not exist, or your Kado key may lack read access.
- It is the note itself, or it lies below the note.
- It carries the tag `MiYo/Tomo/exclude/moc`. When you took the tag off, run `/explore-vault` first.
- Tomo cannot read it.

### Single items in the list

An item can be in the list and still not be possible. The list says why, nothing changes there, and you can deliver the rest. For most of them you can correct the note by hand and run `/connect` again.

- **The note has two places for it**, two lines or a line and a property. Keep one of them.
- **The line cannot be used**: it holds text but no link, is written in an unusual way, or stands in code or in a comment.
- **The property cannot be used**: it holds something other than links (for tags: other than text), or stands there twice.
- **The tags cannot be used**: they stand in the property `tag`, which Obsidian no longer reads, in `tag` and `tags` at once, or several in one text.
- **The frontmatter cannot be read.** Correct it in Obsidian's source mode.
- **Obsidian has not saved or read the frontmatter yet.** Try again in a moment.
- **There is no place for a new line**, or you answered that it should go nowhere.
- **Your settings allow one only**, and there is one already, in the note or in the list.
- **The link would not be certain**: the line names another note of the same name, or the name cannot be written as a link.
- **The MOC or its heading is gone by now**, or Tomo may not use the MOC any more.
- **The related note is gone.**
- **Kado does not know the links** of the note or of the MOC, so Tomo cannot tell which notes your parents are, or whether the MOC lists the note already.
- **Tomo cannot use your settings for parents or related notes**, for example because both have the same marker.

### At delivery

When you approve, Tomo looks at the note, the MOC and the related notes once more. Changes elsewhere in them do not matter as a rule.

- **An item no longer fits**, for example because you changed its place in the meantime: nothing is written. Tomo shows the list with what is there now and asks again. The other items keep your choice.
- **The note cannot be read any more**: nothing is written. Tomo keeps the list.
- **A file of that name is in your inbox already**: Tomo overwrites nothing. As long as no file of this run is in the inbox, Tomo can use another name. Otherwise move or rename that file, then deliver again.
- **Kado cannot be reached, or a file could not be written**: Tomo keeps the list and says so. Deliver again later; what is in the inbox already is not written twice. Once a file may be there, you can only finish the delivery or drop the run.
- **The instruction set left your inbox before its readable file was written**: Tomo does not write it again. Drop the run and start anew if you still need it.
- **The set does not pass Tomo's own check**: nothing is written. This is a fault in Tomo, and trying again does not help.

When you drop a run, Tomo names the files of it that reached your inbox, or asks you to look when it cannot tell. It does not delete them.

## Apply the set in Hashi

Read the readable file if you like, then apply the instruction set in Tomo Hashi. Hashi looks at each place again before it changes something in your note.

### When only a part is applied

Each change stands on its own: one that Hashi refuses or cannot make does not stop the others.

- **The line or property has changed since the delivery**: Hashi refuses that one change and leaves your text as it is. All new related notes are one change, and so are all new tags. You decide in Hashi: **Drop** keeps yours, and **Apply anyway**, where Hashi offers it, puts Tomo's line in its place, without what you added since. See [Hashi Refused a Change Because the Note Changed](../troubleshooting.md#hashi-refused-a-change-because-the-note-changed).
- **The heading in the MOC is gone**: Hashi writes a new one of that name, with the entry below it.
- **Hashi finds no place**, because the line, the callout or the heading in your note is gone, or the place in the MOC, or the whole MOC: that one change fails. Nothing is overwritten. You can correct the place in Hashi's Instruction Fixer, or make the change by hand.
- **You moved or renamed the note**: Hashi does not find it and changes nothing in it. The MOC still gets its entry. After a move the link still leads to the note as a rule; after a new name it does not.

### If you change something by hand before you apply

- **You added the parent, a related note or a tag yourself, in the place the list shows**: Hashi sees that it is done, or refuses the change. Nothing stands there twice.
- **You added it in another place**: Hashi may not notice it. A tag you wrote into the text, for example, comes into the frontmatter as well. A new line for parents or related notes is refused, though, wherever the note has one like it by then.
- **You added the entry to the MOC yourself**: Hashi notices it for certain only when the same line stands in the same section. Otherwise the MOC may list the note twice, and you delete one of the two lines.

## Discard a delivered set

Before you apply it, delete both files from the inbox. The note and the MOC have not changed.

After you applied it, take the links, the tags and the entry out by hand. A parent you replaced stands in the readable file, if you still have it.

## What Claude reads

Which texts Tomo sends to the model, and how long copies stay on your machine: [PRIVACY.md](../../PRIVACY.md#connect).
