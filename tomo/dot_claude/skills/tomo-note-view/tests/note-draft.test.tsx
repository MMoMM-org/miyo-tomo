// version: 0.1.6
// Tests for the tomo-note-view mod under `claude plugin test`: the draft
// pane opens at an AskUserQuestion call while tomo-tmp/note/view.md,
// tomo-tmp/amend/view.md or tomo-tmp/connect/view.md exists, not without
// them, only for the approval dialog (an option labelled deliver, or a preview
// holding the note's title, the amend target or heading, or the path of the
// note to connect, in any language), /note-draft opens it, the pane draws the
// file's text, changes between the three views, and the amend view wins over
// the note view, both over the connect view.
import { expect, test } from 'claude-code/testing'

const VIEW = 'tomo-tmp/note/view.md'
const TEXT =
  'Template: t_meeting · Final name: Atlas/Meetings/Design review.md\n\n' +
  '````markdown\n# Notes\nAll fine\n````\n'

const PANE = {
  plugin: 'tomo-note-view',
  component: 'Pane',
  requestId: 'note-draft',
  props: {
    title: 'Note draft',
    isFocused: false,
    bodyColumns: 60,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 30 },
    view: {},
  },
} as const

const QUESTION = {
  tool: 'AskUserQuestion' as const,
  questions: [
    {
      question: 'Design review: deliver?',
      header: 'Approval',
      multiSelect: false,
      options: [
        { label: 'Deliver', description: 'Deliver the note' },
        { label: 'Abort', description: 'Discard the draft' },
      ],
    },
  ],
}

// Any other dialog: the process destination question of step 9.
const OTHER_QUESTION = {
  tool: 'AskUserQuestion' as const,
  questions: [
    {
      question: 't_meeting: where do the notes go?',
      header: 'Destination',
      multiSelect: false,
      options: [
        { label: '1 Default', description: 'The atomic-note folder' },
        { label: '2 Another folder', description: 'Name a folder' },
      ],
    },
  ],
}

const numbered = (label: string) => ({
  ...QUESTION,
  questions: QUESTION.questions.map(q => ({
    ...q,
    options: q.options.map((o, i) => ({ ...o, label: i === 0 ? label : o.label })),
  })),
})

async function drawn($: any, surface: 'terminal' | 'desktop' = 'terminal') {
  const ui = await $.ui.mount({ ...PANE, surface })
  const markdown = await ui.find({ type: 'Markdown' })
  await ui.unmount()
  return markdown?.text
}

// The kit's command.run takes the full input; the engine fills origin and
// presentation for a typed command, which a test does not model.
const NOTE_DRAFT = { command: 'note-draft' } as any

type Engine = {
  files: Record<string, string>
  opened: string[]
  titles: string[]
  closed: string[]
  commands: string[]
  asked: unknown[]
}

// The engine hands fs ops the path resolved against the working directory.
const fileOf = (files: Record<string, string>, path: string) =>
  Object.keys(files).find(rel => path === rel || path.endsWith('/' + rel))

// Nothing sits beneath the plugin: these hooks stand for the engine.
function engine(on: any, files: Record<string, string>): Engine {
  const seen: Engine = { files, opened: [], titles: [], closed: [], commands: [], asked: [] }
  on('command.register', (_: unknown, e: { name: string }) => {
    seen.commands.push(e.name)
    return { value: { command: e.name } }
  })
  on('ui.open', (_: unknown, e: { id: string; title: string }) => {
    seen.opened.push(e.id)
    seen.titles.push(e.title)
    return { value: { isPlaced: true } }
  })
  on('ui.close', (_: unknown, e: { id: string }) => {
    seen.closed.push(e.id)
    return { value: undefined }
  })
  // One pane per id; opening an open id retitles it, as the engine does.
  on('ui.panes', () => ({
    value: [...new Set(seen.opened)]
      .filter(id => !seen.closed.includes(id))
      .map(id => ({
        id,
        title: seen.titles[seen.opened.lastIndexOf(id)],
        isShown: true,
        isFocused: false,
        isPlaced: true,
      })),
  }))
  on('fs.exists', (_: unknown, e: { path: string }) => ({ value: fileOf(seen.files, e.path) !== undefined }))
  on('fs.read', (_: unknown, e: { path: string }) => {
    const rel = fileOf(seen.files, e.path)
    if (rel === undefined) throw new Error('ENOENT')
    return { value: seen.files[rel] }
  })
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('tool.call', (_: unknown, e: { tool: string; questions?: unknown }) => {
    if (e.tool === 'AskUserQuestion') seen.asked.push(e.questions)
    return { result: { engine: true } }
  })
  on('command.run', () => ({ text: 'engine' }))
  return seen
}

async function start($: any) {
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
}

test('the pane opens at the approval dialog while view.md exists', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(QUESTION)
  expect(seen.opened).toContain('note-draft')
})

test('no pane opens at a dialog without view.md', async ($, on) => {
  const seen = engine(on, {})
  await start($)
  await $.tool.call(QUESTION)
  expect(seen.opened).not.toContain('note-draft')
})

test('/note-draft is registered and opens the pane', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  expect(seen.commands).toContain('note-draft')
  const ran = await $.command.run(NOTE_DRAFT)
  expect(seen.opened).toContain('note-draft')
  expect(ran.text).toBe('Draft pane opened.')
})

test('/note-draft without a staged draft says so and opens nothing', async ($, on) => {
  const seen = engine(on, {})
  await start($)
  const ran = await $.command.run(NOTE_DRAFT)
  expect(ran.text).toBe('No staged /amend, /note or /connect draft.')
  expect(seen.opened).not.toContain('note-draft')
})

test('the pane draws the text of view.md, on every surface', async ($, on) => {
  engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(QUESTION)
  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    const drawn = await ui.find({ type: 'Markdown' })
    expect(drawn?.text).toBe(TEXT)
    await ui.unmount()
  }
})

test('a Bash call after the draft is gone closes the pane', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(QUESTION)
  delete seen.files[VIEW]
  await $.tool.call({ tool: 'Bash', command: 'python3 scripts/note-instructions.py drop --stem x' })
  expect(seen.closed).toContain('note-draft')
})

test('a dialog without a Deliver option opens no pane, even with view.md', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(OTHER_QUESTION)
  expect(seen.opened).not.toContain('note-draft')
})

test('a numbered "1 Deliver" option opens the pane', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(numbered('1 Deliver'))
  expect(seen.opened).toContain('note-draft')
})

test('control characters other than tab and newline are not drawn', async ($, on) => {
  engine(on, { [VIEW]: 'Template: t\u001b[31m red\u0000x\tok\n' })
  await start($)
  await $.tool.call(QUESTION)
  expect(await drawn($)).toBe('Template: t[31m redx\tok\n')
})

test('a Bash call while the pane is open shows the changed view.md', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(QUESTION)
  seen.files[VIEW] = 'Template: t_meeting · Final name: Atlas/Meetings/Renamed.md\n'
  await $.tool.call({ tool: 'Bash', command: 'python3 scripts/note-instructions.py stage --stem x' })
  expect(await drawn($)).toBe('Template: t_meeting · Final name: Atlas/Meetings/Renamed.md\n')
  expect(seen.closed).not.toContain('note-draft')
})

test('any dialog closes a stale pane once view.md is gone', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(QUESTION)
  delete seen.files[VIEW]
  await $.tool.call(OTHER_QUESTION)
  expect(seen.closed).toContain('note-draft')
})

const NOTE = '---\ntitle: "Design review"\n---\n# Notizen\nAlles gut\n'
const TITLED = 'Template: t_meeting · Final name: Atlas/Meetings/Design review.md\n\n' +
  '````markdown\n' + NOTE + '````\n'
const HEADED_NOTE = '---\ndate: 2026-11-06\n---\n# Retro Q3\nfine\n'
const HEADED = 'Template: t_retro · Final name: Atlas/Retro Q3.md\n\n````markdown\n' + HEADED_NOTE + '````\n'

const german = (preview: string) => ({
  tool: 'AskUserQuestion' as const,
  questions: [
    {
      question: 'Notiz abliefern?',
      header: 'Freigabe',
      multiSelect: false,
      options: [
        { label: '1 Abliefern', description: 'Notiz liefern', preview },
        { label: '2 Etwas ändern', description: 'Ändern', preview },
        { label: '3 Abbrechen', description: 'Verwerfen', preview },
      ],
    },
  ],
})

test('German labels with the note in the preview open the pane (frontmatter title)', async ($, on) => {
  const seen = engine(on, { [VIEW]: TITLED })
  await start($)
  // Only the frontmatter part, so the heading cannot be what matched.
  await $.tool.call(german('Template: t_meeting\n\n---\ntitle: "Design review"\n---\n'))
  expect(seen.opened).toContain('note-draft')
})

test('the first heading is the title when the frontmatter has none', async ($, on) => {
  const seen = engine(on, { [VIEW]: HEADED })
  await start($)
  await $.tool.call(german(HEADED_NOTE))
  expect(seen.opened).toContain('note-draft')
})

test('an unrelated dialog whose preview lacks the title opens no pane', async ($, on) => {
  const seen = engine(on, { [VIEW]: TITLED })
  await start($)
  await $.tool.call(german('note_include: t_*\nmatched: 4'))
  expect(seen.opened).not.toContain('note-draft')
})

test('a lower-case deliver label opens the pane', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(numbered('deliver'))
  expect(seen.opened).toContain('note-draft')
})

// ── the /amend view (tomo-tmp/amend/view.md, written by amend-instructions.py stage) ──

const AMEND_VIEW = 'tomo-tmp/amend/view.md'
const AMEND_TARGET = 'Atlas/Ikigai.md'
const AMEND_HEADING = 'Hintergrund: Ikigai'
const AMEND_HEADER =
  `Target: ${AMEND_TARGET} · Heading: ${AMEND_HEADING} · Placement: replaces the section · ` +
  'Inbox files: 2026-12-24_101500_instructions.json, 2026-12-24_101500_instructions.md'
const AMEND_TEXT =
  AMEND_HEADER + '\n\n````diff\n  ## Hintergrund: Ikigai\n- alt\n+ neu\n  ## Notizen\n````\n\n' +
  'Subsections under this heading are replaced too.\n'

const lastTitle = (seen: Engine) => seen.titles[seen.titles.length - 1]

test('the amend view opens the pane titled "Amend draft" at a Deliver question', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  expect(seen.opened).toContain('note-draft')
  expect(lastTitle(seen)).toBe('Amend draft')
})

test('German labels with the amend header in the preview open the pane', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(german(AMEND_HEADER))
  expect(seen.opened).toContain('note-draft')
  expect(lastTitle(seen)).toBe('Amend draft')
})

test('a German preview naming only the amend target opens the pane', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(german(`Ziel: ${AMEND_TARGET}`))
  expect(seen.opened).toContain('note-draft')
})

test('a German preview naming only the amend heading opens the pane', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(german(`Überschrift: ${AMEND_HEADING}`))
  expect(seen.opened).toContain('note-draft')
})

test('a German preview without the amend target or heading opens no pane', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(german('note_include: t_*\nmatched: 4'))
  expect(seen.opened).not.toContain('note-draft')
})

test('the pane draws the amend view with its new and removed lines', async ($, on) => {
  engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  const text = await drawn($)
  expect(text).toBe(AMEND_TEXT)
  expect(text).toContain('\n+ neu\n')
  expect(text).toContain('\n- alt\n')
})

test('with only the /note view the pane is titled "Note draft" and draws it', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT })
  await start($)
  await $.tool.call(QUESTION)
  expect(lastTitle(seen)).toBe('Note draft')
  expect(await drawn($)).toBe(TEXT)
})

test('the amend view wins when both views exist', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT, [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  expect(lastTitle(seen)).toBe('Amend draft')
  expect(await drawn($)).toBe(AMEND_TEXT)
})

test('with both views only the amend marks count', async ($, on) => {
  const seen = engine(on, { [VIEW]: TITLED, [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(german('Template: t_meeting\n\n---\ntitle: "Design review"\n---\n'))
  expect(seen.opened).not.toContain('note-draft')
})

test('the question reaches the engine unchanged, previews included', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  const asked = german(AMEND_TEXT)
  const sent = JSON.parse(JSON.stringify(asked.questions))
  const ran = await $.tool.call(asked)
  expect(seen.opened).toContain('note-draft')
  expect(seen.asked).toEqual([sent])
  expect(ran).toEqual({ result: { engine: true } })
})

test('/note-draft with only the amend view opens the "Amend draft" pane', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  const ran = await $.command.run(NOTE_DRAFT)
  expect(seen.opened).toContain('note-draft')
  expect(lastTitle(seen)).toBe('Amend draft')
  expect(ran.text).toBe('Draft pane opened.')
})

test('a Bash call after the amend view is gone retitles the pane to the /note view', async ($, on) => {
  const seen = engine(on, { [VIEW]: TEXT, [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  expect(lastTitle(seen)).toBe('Amend draft')
  delete seen.files[AMEND_VIEW]
  await $.tool.call({ tool: 'Bash', command: 'python3 scripts/amend-instructions.py drop --stem x' })
  expect(lastTitle(seen)).toBe('Note draft')
  expect(await drawn($)).toBe(TEXT)
  expect(seen.closed).not.toContain('note-draft')
})

test('a Bash call that keeps the shown view does not reopen the pane', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  const opens = seen.opened.length
  await $.tool.call({ tool: 'Bash', command: 'python3 scripts/amend-instructions.py stage --stem x' })
  expect(seen.opened.length).toBe(opens)
})

// ── the /connect view (tomo-tmp/connect/view.md, written by connect-instructions.py) ──

const CONNECT_VIEW = 'tomo-tmp/connect/view.md'
const CONNECT_NOTE = 'Recipes/Okonomiyaki.md'
const CONNECT_LIST =
  '\n\n**1.** Parent `Cooking (MOC)` · add\n- now: `up:: [[Food (MOC)]]`\n' +
  '- new: `up:: [[Food (MOC)]], [[Cooking (MOC)]]`\n'
const CONNECT_TEXT = 'Note: `' + CONNECT_NOTE + '` · MOC: `Maps/Cooking (MOC).md`' + CONNECT_LIST

test('the connect view opens the pane titled "Connect list" at a Deliver question', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: CONNECT_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  expect(seen.opened).toContain('note-draft')
  expect(lastTitle(seen)).toBe('Connect list')
  expect(await drawn($)).toBe(CONNECT_TEXT)
})

test('a German preview naming only the path of the note to connect opens the pane', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: CONNECT_TEXT })
  await start($)
  await $.tool.call(german(`Notiz: ${CONNECT_NOTE}`))
  expect(lastTitle(seen)).toBe('Connect list')
})

test('a German preview without the path of the note opens no pane, even with the MOC', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: CONNECT_TEXT })
  await start($)
  await $.tool.call(german('MOC: Maps/Cooking (MOC).md'))
  expect(seen.opened).not.toContain('note-draft')
})

test('the path is found in a header without a MOC', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: 'Note: `' + CONNECT_NOTE + '`' + CONNECT_LIST })
  await start($)
  await $.tool.call(german(`Notiz: ${CONNECT_NOTE}`))
  expect(seen.opened).toContain('note-draft')
})

test('the path is found in a header whose code span is padded', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: 'Note: `` `Odd` note.md `` · MOC: `Maps/Food.md`' + CONNECT_LIST })
  await start($)
  await $.tool.call(german('Notiz: `Odd` note.md'))
  expect(seen.opened).toContain('note-draft')
})

test('/note-draft with only the connect view opens the "Connect list" pane', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: CONNECT_TEXT })
  await start($)
  const ran = await $.command.run(NOTE_DRAFT)
  expect(lastTitle(seen)).toBe('Connect list')
  expect(ran.text).toBe('Draft pane opened.')
})

test('the pane changes between the three views after a Bash call and closes without one', async ($, on) => {
  const seen = engine(on, { [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  const swap = async (gone: string, next?: [string, string]) => {
    delete seen.files[gone]
    if (next) seen.files[next[0]] = next[1]
    await $.tool.call({ tool: 'Bash', command: 'python3 scripts/connect-instructions.py propose --stem x' })
  }
  await swap(AMEND_VIEW, [CONNECT_VIEW, CONNECT_TEXT])
  expect(lastTitle(seen)).toBe('Connect list')
  expect(await drawn($)).toBe(CONNECT_TEXT)
  await swap(CONNECT_VIEW, [VIEW, TEXT])
  expect(lastTitle(seen)).toBe('Note draft')
  expect(await drawn($)).toBe(TEXT)
  await swap(VIEW, [CONNECT_VIEW, CONNECT_TEXT])
  expect(lastTitle(seen)).toBe('Connect list')
  expect(seen.closed).not.toContain('note-draft')
  await swap(CONNECT_VIEW)
  expect(seen.closed).toContain('note-draft')
})

test('a changed list is drawn in the open pane without reopening it', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: CONNECT_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  const opens = seen.opened.length
  seen.files[CONNECT_VIEW] = CONNECT_TEXT.replace('· add', '· keep')
  await $.tool.call({ tool: 'Bash', command: 'python3 scripts/connect-instructions.py choose --stem x' })
  expect(await drawn($)).toBe(CONNECT_TEXT.replace('· add', '· keep'))
  expect(seen.opened.length).toBe(opens)
})

test('the amend and the note view win over a connect view', async ($, on) => {
  const seen = engine(on, { [CONNECT_VIEW]: CONNECT_TEXT, [VIEW]: TEXT, [AMEND_VIEW]: AMEND_TEXT })
  await start($)
  await $.tool.call(QUESTION)
  expect(lastTitle(seen)).toBe('Amend draft')
  delete seen.files[AMEND_VIEW]
  await $.tool.call(QUESTION)
  expect(lastTitle(seen)).toBe('Note draft')
})
