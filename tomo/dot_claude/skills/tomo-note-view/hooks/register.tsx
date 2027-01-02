// version: 0.3.0
// tomo-note-view: draws the staged /amend, /note or /connect draft in a side
// pane so the user sees it whole at the approval question, whatever the model wrote.
// WHY: docs/tomo/dot_claude/skills/tomo-note-view.md
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { NoteDraftView } from '../types'

const PANE = 'note-draft'
const NO_DRAFT = 'No staged /amend, /note or /connect draft.'
// The approval dialog: an option labelled Deliver, or, in any language, a
// preview holding one of the shown view's marks.
const APPROVAL_LABEL = /deliver/i
const MIN_TITLE = 3

type Option = { label?: string; preview?: string }
type Question = { options?: readonly Option[] }

// The note inside view.md's fence: the line after ````markdown up to the
// closing fence of the same length.
function fencedNote(view: string): string {
  const open = /^(`{4,})markdown$/m.exec(view)
  if (!open) return ''
  const body = view.slice(open.index + open[0].length + 1)
  const close = body.lastIndexOf('\n' + open[1])
  return close < 0 ? body : body.slice(0, close + 1)
}

// The frontmatter title (quotes removed), else the first "# " heading.
function noteTitle(view: string): string {
  const note = fencedNote(view)
  const front = /^---\n([\s\S]*?)\n---\n/.exec(note)
  const titled = front && /^title:[ \t]*(.+?)[ \t]*$/m.exec(front[1] ?? '')
  const title = titled?.[1]?.replace(/^(["'])(.*)\1$/, '$2').trim()
  if (title && title.length >= MIN_TITLE) return title
  const rest = front ? note.slice(front[0].length) : note
  const heading = /^# +(.+?)[ \t]*$/m.exec(rest)?.[1] ?? ''
  return heading.length >= MIN_TITLE ? heading : ''
}

function noteMarks(view: string): string[] {
  const title = noteTitle(view)
  return title ? [title] : []
}

// The target and the heading from the amend view's first line.
function amendMarks(view: string): string[] {
  const header = /^Target: (.+?) · Heading: (.+?) · Placement: /.exec(view)
  return (header ? [header[1], header[2]] : []).filter(
    (mark): mark is string => (mark ?? '').length >= MIN_TITLE)
}

// The path of the note from the connect view's first line, without its code span.
function connectMarks(view: string): string[] {
  const header = /^Note: (`+)( ?)(.+?)\2\1(?: · MOC: |\n)/.exec(view)
  const path = header?.[3] ?? ''
  return path.length >= MIN_TITLE ? [path] : []
}

type ViewSource = { path: string; title: string; marks: (view: string) => string[] }

// The first existing file is shown: /amend wins over /note, both over /connect.
const VIEW_PATHS: readonly ViewSource[] = [
  { path: 'tomo-tmp/amend/view.md', title: 'Amend draft', marks: amendMarks },
  { path: 'tomo-tmp/note/view.md', title: 'Note draft', marks: noteMarks },
  { path: 'tomo-tmp/connect/view.md', title: 'Connect list', marks: connectMarks },
]

type Shown = { text: string; title: string; marks: string[] }

function isApproval(questions: readonly Question[] | undefined, marks: readonly string[]): boolean {
  return (questions ?? []).some(q =>
    (q.options ?? []).some(o =>
      APPROVAL_LABEL.test(o.label ?? '') || marks.some(mark => (o.preview ?? '').includes(mark))))
}

const view = atom({ plugin: 'tomo-note-view', key: 'view' } as const, { text: '' } as NoteDraftView, {
  shape: 'view-1',
})

// The Markdown element takes tab and newline as its only control characters.
const drawable = (text: string): string =>
  text.replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, '')

async function readSource($: EngineInterface, source: ViewSource): Promise<Shown | undefined> {
  try {
    if (!(await $.fs.exists(source.path))) return undefined
    const text = await $.fs.read(source.path)
    if (typeof text !== 'string') return undefined
    return { text: drawable(text), title: source.title, marks: source.marks(text) }
  } catch {
    return undefined
  }
}

async function readView($: EngineInterface): Promise<Shown | undefined> {
  for (const source of VIEW_PATHS) {
    const shown = await readSource($, source)
    if (shown) return shown
  }
  return undefined
}

async function openTitle($: EngineInterface): Promise<string | undefined> {
  const panes = await $.ui.panes()
  return panes.find(pane => pane.id === PANE)?.title
}

async function isOpen($: EngineInterface): Promise<boolean> {
  return (await openTitle($)) !== undefined
}

async function openPane($: EngineInterface, shown: Shown): Promise<void> {
  await update($, view, () => ({ text: shown.text }))
  const opened = await $.ui.open({ id: PANE, title: shown.title })
  if (!opened.isPlaced) {
    $.ui.log(`tomo-note-view: the draft pane waits (${opened.reason}); run /note-draft to show it.`)
  }
}

async function closePane($: EngineInterface): Promise<void> {
  if (await isOpen($)) await $.ui.close({ id: PANE })
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'note-draft',
      description: 'Show the staged /amend, /note or /connect draft in a side pane',
    })
    return next(e)
  })

  on('command.run', { command: 'note-draft' }, async $ => {
    const shown = await readView($)
    if (shown === undefined) return { text: NO_DRAFT }
    await openPane($, shown)
    return { text: 'Draft pane opened.' }
  })

  on('tool.call', { tool: 'AskUserQuestion' }, async ($, e, next) => {
    const shown = await readView($)
    if (shown === undefined) await closePane($)
    else if (isApproval(e.questions, shown.marks)) await openPane($, shown)
    return next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const ran = await next(e)
    const title = await openTitle($)
    if (title !== undefined) {
      const shown = await readView($)
      if (shown === undefined) await closePane($)
      else if (shown.title !== title) await openPane($, shown)
      else await update($, view, () => ({ text: shown.text }))
    }
    return ran
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Markdown, Text } = $.ui.resolve(e)
    const { text } = await read($, view)
    if (!text) return <Text dimColor>{NO_DRAFT}</Text>
    return <Markdown text={text} />
  })
}
