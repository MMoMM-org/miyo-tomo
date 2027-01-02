# Connect a note you already filed

`/connect` gives one filed note its place in your vault: a parent MOC, an entry in that MOC, related notes and tags. Type `/connect` with the name of the note, or ask in plain words, for example "connect my Okonomiyaki note". Tomo shows one list of proposals. You correct it, approve it once, and apply the result in Tomo Hashi. Until then neither the note nor the MOC changes.

## Before you start

- **Update Tomo Hashi to 0.36.0 or later**, before you update Tomo.
- **Run `/explore-vault` once.** Tomo knows your MOCs from it. Run it again when you have added MOCs; until then Tomo proposes none of the new ones, but you can ask for one by name.
- **Let Obsidian save the note.** Tomo cannot see text that is not saved yet. After you typed in the note, wait about two seconds.
- **Check what your Kado key can read.** Tomo needs the note, your MOCs and the notes that may be related. Write access to the inbox is enough; see [Setup → Kado Connection](../setup.md#4-kado-connection).

## Name the note

One run connects one note. Its name is enough, and a path or a pasted `[[link]]` works too. Without a name, Tomo asks for it.

- When several notes have that name, Tomo lists them with their paths and waits until you pick one.
- When no note has exactly that name, Tomo offers those whose names contain it. It never picks one by itself.

The note may be a MOC itself. Tomo then proposes neither this MOC nor one that lies below it as the parent. For the order of your MOCs it goes by the last `/explore-vault` and by the parents that stand in the MOC it proposes.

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

Every item has a number, which it keeps for the whole run. After the title stands the current choice, here `add` and `take`. Below it you see:

- **now** and **new**: what the note holds, and what it will hold. For the MOC: whether it lists the note, and the line that comes in.
- **where**: the place of a new line, with the lines above and below it.
- **why**: Tomo's reason, or that you asked for it.
- **other choices**: what you can choose instead.
- **also fitting**: up to two other MOCs. Ask for one of them, or for any other MOC, when you like it better.

What has no item stands at the end under **Without a number**, with the reason. For example, the MOC may list the note already.

Tomo writes the reasons, questions and answers in the language of your message. The labels of the list are always English. The name for a new section follows the language of the MOC.

## Your choices

| Choice | What it does |
|---|---|
| `take` | The change is made. |
| `drop` | The change is not made. The item stays in the list as dropped, and you can take it again. |
| `add` | The new parent comes in beside the ones you have. |
| `replace` | The new parent comes in, and the one you name goes out. |
| `keep` | Your parents stay as they are. |

A note that has a parent already offers `add`, `replace` and `keep` for the parent, and not `take` and `drop`. All other items offer `take` and `drop`. With several parents, `replace:1`, `replace:2` and so on say which one goes out.

### A parent

When the note has a parent, `add` is preset. If your settings allow one parent only, there is no `add`, and `keep` is preset. When you ask for a certain MOC yourself and only one parent is allowed, `replace` is preset. If the note has several parents then, Tomo asks which one goes.

With `replace`, only that one link goes. Other links and text on the line stay.

**The MOC of a replaced parent still lists the note.** Tomo does not take the old entry out; do that yourself if you want it gone.

When your current parent fits best, Tomo says so and proposes no other. When no MOC fits, Tomo says that too and points to [`/moc-propose`](moc-propose.md), which can propose a new one. Related notes and tags are still proposed where there are any.

Tomo does not propose a MOC whose title begins with a classification number, such as `2600 - Applied Sciences`. You can ask for it.

### The entry in the MOC

The entry goes into the MOC you choose as the parent, below the last entry of the section that fits. If no section fits, Tomo proposes a new one, marked as new.

With `keep`, the entry goes into the MOC of a parent you have, if that MOC does not list the note yet. With `keep`, nothing goes into the new MOC.

If the note has no parent yet, you can drop the parent and still take the entry. The entry can be dropped in both cases, and the parent stays as you chose it.

When a MOC keeps its list in a callout, the entry goes below the callout, not into it.

### Related notes and tags

One list holds at most three related notes from Tomo. It looks in the section of the MOC that fits, then among notes that share a tag with yours, if Tomo may propose tags of that prefix. A tag that more than 50 notes have does not count. You can name other notes yourself.

Tags come from the prefixes Tomo may propose ([Configuration](../configuration.md)). You can also type a tag with another prefix, or without one. When a prefix has a fixed list and your value is not in it, Tomo asks once whether to use it anyway. Without tag prefixes in your settings, Tomo leaves tags out and says so.

Tomo removes no related note and no tag. What is there stays as it is, and the new ones are added.

**Comments in the frontmatter are lost** when Hashi changes a property there. This comes from Obsidian. The list says so when it applies to your note.

### Where a new line goes

Tomo uses the place where the note keeps its parents or related notes already, in the text or in the frontmatter. If it has none, your settings decide: a property in the frontmatter, or the callout for links if the note has one.

When there is none, Tomo asks under which heading the new line should go. Answer with a heading, or say that it should go nowhere. Then nothing changes for this item, and the others stay.

## Deliver, change something or abort

Tomo asks for your approval and shows the list with the question. It also opens in a side pane, titled "Connect list", when the terminal is wide enough. `/note-draft` opens the pane at any time; see [the draft side pane](note.md#the-draft-side-pane).

- **Deliver** writes two files into your inbox: the instruction set and its readable version. The note and the MOC have not changed yet.
- **Change something** takes your corrections in plain words, for example `1 replace, 4 drop`, and shows the whole list again. You can also ask for another MOC, another section, a related note or a tag.
- **Abort** discards the list. Nothing in your vault has changed.

When nothing in the list would change anything, Tomo does not offer Deliver. When the note is connected already, Tomo says so and writes nothing.

If a run was interrupted, the next `/connect` shows it first and offers to resume or drop it. Your choices are kept. What no longer fits is proposed again. A run that had shown no list yet starts again from the beginning. When a file of it may be in your inbox already, Tomo offers to finish or drop it; the list can no longer be changed.

After the delivery Tomo names both files, the note, the MOC and each change.

## What Tomo refuses

### Before the list

In these cases Tomo says why, and writes nothing:

- **The note is in your inbox.** Use `/inbox` for it.
- **The note holds a section of `/review`.** Use `/review` for it.
- **Tomo cannot read the note.** It may not exist, or your Kado key may lack read access.
- **Tomo has no list of your MOCs.** Run `/explore-vault` first.
- **An instruction set that changes the same note still waits in your inbox.** Tomo names the file and asks whether to go on or stop. Best apply that set first.

When Tomo cannot read a set in your inbox, it names the file and goes on. The tag `MiYo/Tomo/exclude/note` stops nothing here: it only keeps the note out of [`/moc-propose`](moc-propose.md).

### What you ask for

The list stays when Tomo cannot do what you ask for:

- **A tag Obsidian does not read as one tag**, such as one with a space in it or one of digits only. Tomo asks for another.
- **A tag value that is not in the fixed list of its prefix.** Tomo asks once whether to use it anyway.
- **A related note that Tomo does not find.** Tomo asks which one you mean.
- **A heading the MOC does not have.** Tomo lists the ones it has; you can also name a new section.
- **A heading the note does not have, or has twice**, for a new line. Tomo asks again.
- **A number or choice the list does not have.** Nothing changes, and Tomo says what was wrong.

Tomo does not use a MOC you ask for when one of these is true. You can name another one.

- Tomo finds no note of that name. Give its path.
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
- **Your settings allow one only**, and there is one already.
- **The link would not be certain**: the line names another note of the same name, or the name cannot be written as a link.
- **The MOC or its heading is gone or may not be used**, since Tomo looked at it.
- **The related note is gone.**
- **Kado does not know the links** of the note or of the MOC, so Tomo cannot tell which notes your parents are, or whether the MOC lists the note already.
- **Parents or related notes are not set up** in your settings.

### At delivery

When you approve, Tomo reads the note, the MOC and the related notes once more. A change elsewhere in these notes does not matter.

- **An item no longer fits**, for example because you changed its place in the meantime: nothing is written. Tomo shows the list with what is there now and asks again. The other items keep your choice.
- **The note cannot be read any more**: nothing is written. Tomo keeps the list.
- **A file of that name is in your inbox already**: Tomo overwrites nothing. As long as no file of this run is in the inbox, Tomo can use another name. Otherwise move the file in the way, then deliver again.
- **Kado cannot be reached, or a file could not be written**: Tomo keeps the list and says so. Deliver again later; what is in the inbox already is not written twice. Once a file may be there, you can only finish the delivery or drop the run.
- **The instruction set left your inbox before its readable file was written**: Tomo does not write it again. Drop the run and start anew if you still need it.
- **The set does not pass Tomo's own check**: nothing is written. This is a fault in Tomo, and trying again does not help.

When you drop a run, Tomo names the files of it that reached your inbox, or asks you to look when it cannot tell. It does not delete them.

## Apply the set in Hashi

Read the readable file if you like, then apply the instruction set in Tomo Hashi. Hashi looks at each place again before it changes something in your note.

### When only a part is applied

Each change stands on its own: one that Hashi refuses does not stop the others.

- **You changed the parents, the related notes or the tags after delivery**: Hashi refuses that one change and leaves your text as it is. All new related notes are one change, and so are all new tags. You decide in Hashi: **Drop** keeps yours, and **Apply anyway**, where Hashi offers it, puts Tomo's line in its place, without what you added since. See [Hashi Refused a Change Because the Note Changed](../troubleshooting.md#hashi-refused-a-change-because-the-note-changed).
- **The heading in the MOC is gone**: Hashi writes it again with the entry below it. If the place for that is gone too, or the whole MOC, the entry fails and the changes in your note are made all the same. Nothing in the MOC is overwritten. You can correct the place in Hashi's Instruction Fixer, or add the entry by hand.
- **You moved or renamed the note**: Hashi does not find it and changes nothing in it. The MOC still gets its entry. After a move the link still leads to the note as a rule; after a new name it does not.

### If you change something by hand before you apply

- **You added the parent, a related note or a tag yourself, in the place the list shows**: Hashi sees that it is done, or refuses the change. Nothing stands there twice. In another place, Hashi does not notice it.
- **You added the entry to the MOC yourself**: Hashi notices it only when the same line stands in the same section. Otherwise the MOC lists the note twice, and you delete one of the two lines.

## Discard a delivered set

Before you apply it, delete both files from the inbox. The note and the MOC have not changed.

After you applied it, take the links, the tags and the entry out by hand. A parent you replaced stands in the readable file, if you still have it.

## What Claude reads

Which texts Tomo sends to the model, and how long copies stay on your machine: [PRIVACY.md](../../PRIVACY.md#connect).
