import { expect, test } from 'claude-code/testing'

// The bar is the first child of the row the mod draws.
type Drawn = { children?: { props?: { backgroundColor?: string } }[] } | undefined

const barColor = async (ui: { find: (q: object) => Promise<Drawn> }) =>
  (await ui.find({ type: 'Box' }))?.children?.[0]?.props?.backgroundColor

const NOON = new Date(2026, 10, 3, 12, 5).getTime()

const userMessage = (requestId: string, origin: object, from?: object) => ({
  plugin: 'repo',
  component: 'UserMessage',
  requestId,
  surface: 'terminal',
  props: { text: 'hello', origin, isExpanded: false, ...(from === undefined ? {} : { from }) },
} as const)

const ran = (stdout: string) => ({ value: { exitCode: stdout === '' ? 1 : 0, stdout, stderr: '' } })

// No ~/.claude/chat-names.json: git's user.name and "Claude".
const GIT_NAME = (_: unknown, e: { argv: string[] }) =>
  ran(e.argv[0] === 'git' ? 'antoine-tena\n' : '')

test("the person's message gets a blue bar, their git name and the time", async ($, on) => {
  on('clock.now', () => ({ value: NOON }))
  on('process.run', GIT_NAME)
  const ui = await $.ui.mount(userMessage('m1', { kind: 'unclassified' }))
  expect((await ui.find({ type: 'Text', text: /12:05/ }))?.text).toBe('12:05')
  expect((await ui.find({ type: 'Text', text: /antoine-tena/ }))?.text).toBe('antoine-tena')
  expect(await barColor(ui)).toBe('professionalBlue')
  await ui.unmount()
})

test("the person's message typed in the prompt box gets a blue bar, not 'composer'", async ($, on) => {
  on('clock.now', () => ({ value: NOON }))
  on('process.run', GIT_NAME)
  const ui = await $.ui.mount(userMessage('m3', { kind: 'composer' }))
  expect(await ui.find({ type: 'Text', text: /composer/ })).toBeUndefined()
  expect(await barColor(ui)).toBe('professionalBlue')
  await ui.unmount()
})

test('a message from another session gets a gray bar and its name', async ($, on) => {
  on('clock.now', () => ({ value: NOON }))
  const ui = await $.ui.mount(userMessage('m2', { kind: 'peer' }, { name: 'ion-host' }))
  expect((await ui.find({ type: 'Text', text: /ion-host/ }))?.text).toBe('ion-host')
  expect(await barColor(ui)).toBe('inactive')
  await ui.unmount()
})

test("Claude's reply gets a bar in Claude's color and Claude's name", async ($, on) => {
  on('clock.now', () => ({ value: NOON }))
  on('process.run', GIT_NAME)
  const ui = await $.ui.mount({
    plugin: 'repo',
    component: 'AssistantMessage',
    requestId: 'r1',
    surface: 'terminal',
    props: { text: 'done', isFirstOfReply: true },
  })
  expect((await ui.find({ type: 'Text', text: /^Claude$/ }))?.text).toBe('Claude')
  expect(await barColor(ui)).toBe('claude')
  await ui.unmount()
})

test('the names chosen with /repo:names replace the real ones', async ($, on) => {
  // Later than the names read by the tests above, so they are read again.
  on('clock.now', () => ({ value: NOON + 3_600_000 }))
  on('process.run', (_, e) =>
    e.argv[0] === 'git' ? ran('antoine-tena') : ran('{"person": "Antoine", "claude": "Ion"}'),
  )
  const ui = await $.ui.mount(userMessage('m4', { kind: 'composer' }))
  expect((await ui.find({ type: 'Text', text: /^Antoine$/ }))?.text).toBe('Antoine')
  await ui.unmount()
  const reply = await $.ui.mount({
    plugin: 'repo',
    component: 'AssistantMessage',
    requestId: 'r2',
    surface: 'terminal',
    props: { text: 'done', isFirstOfReply: true },
  })
  expect((await reply.find({ type: 'Text', text: /^Ion$/ }))?.text).toBe('Ion')
  await reply.unmount()
})

test("Claude's reply shows the time on its name's line, the first of the reply only", async ($, on) => {
  on('clock.now', () => ({ value: NOON }))
  on('process.run', GIT_NAME)
  const first = await $.ui.mount({
    plugin: 'repo',
    component: 'AssistantMessage',
    requestId: 'r3',
    surface: 'terminal',
    props: { text: 'done', isFirstOfReply: true },
  })
  expect((await first.find({ type: 'Text', text: /12:05/ }))?.text).toBe('12:05')
  await first.unmount()
  const next = await $.ui.mount({
    plugin: 'repo',
    component: 'AssistantMessage',
    requestId: 'r4',
    surface: 'terminal',
    props: { text: 'more', isFirstOfReply: false },
  })
  expect(await next.find({ type: 'Text', text: /12:05/ })).toBeUndefined()
  await next.unmount()
})

test('a message first drawn another day shows its date before the time', async ($, on) => {
  let now = new Date(2026, 10, 2, 21, 11).getTime()
  on('clock.now', () => ({ value: now }))
  on('process.run', GIT_NAME)
  const yesterday = await $.ui.mount(userMessage('m5', { kind: 'composer' }))
  expect((await yesterday.find({ type: 'Text', text: /21:11/ }))?.text).toBe('21:11')
  await yesterday.unmount()
  now = NOON
  const today = await $.ui.mount(userMessage('m5', { kind: 'composer' }))
  expect((await today.find({ type: 'Text', text: /21:11/ }))?.text).toBe('2 nov. 21:11')
  await today.unmount()
})

test('what came from elsewhere takes the name and color chosen for it', async ($, on) => {
  // Later than the names read by the tests above, so they are read again.
  on('clock.now', () => ({ value: NOON + 7_200_000 }))
  on('process.run', (_, e: { argv: string[] }) => {
    const command = e.argv.join(' ')
    if (command.includes('chat-names.json')) {
      return ran('{"others": {"task-notification": "Tâches"}}')
    }
    return ran(command.includes('chat-colors.json') ? '{"others": "#a78bfa"}' : 'antoine-tena')
  })
  const task = await $.ui.mount(userMessage('m6', { kind: 'task-notification' }))
  expect((await task.find({ type: 'Text', text: /^Tâches$/ }))?.text).toBe('Tâches')
  expect(await barColor(task)).toBe('#a78bfa')
  await task.unmount()
  // Not renamed: its own name, in the same color.
  const peer = await $.ui.mount(userMessage('m7', { kind: 'peer' }, { name: 'ion-host' }))
  expect((await peer.find({ type: 'Text', text: /^ion-host$/ }))?.text).toBe('ion-host')
  expect(await barColor(peer)).toBe('#a78bfa')
  await peer.unmount()
})

test("the person's name stays when reading it again fails", async ($, on) => {
  // Later than the names read by the tests above, so they are read again.
  let now = NOON + 10_800_000
  let gitFails = false
  on('clock.now', () => ({ value: now }))
  on('process.run', (_, e: { argv: string[] }) =>
    ran(e.argv[0] === 'git' && !gitFails ? 'antoine-tena\n' : ''),
  )
  const first = await $.ui.mount(userMessage('m8', { kind: 'composer' }))
  expect((await first.find({ type: 'Text', text: /^antoine-tena$/ }))?.text).toBe('antoine-tena')
  await first.unmount()
  // The names read again, git's run failing this time.
  now += 60_000
  gitFails = true
  const second = await $.ui.mount(userMessage('m9', { kind: 'composer' }))
  expect((await second.find({ type: 'Text', text: /^antoine-tena$/ }))?.text).toBe('antoine-tena')
  expect(await barColor(second)).toBe('professionalBlue')
  await second.unmount()
})

test("the person's messages move to the right when chosen, Claude's stay on the left", async ($, on) => {
  // Later than the names read by the tests above, so they are read again.
  on('clock.now', () => ({ value: NOON + 14_400_000 }))
  on('process.run', (_, e: { argv: string[] }) => {
    const command = e.argv.join(' ')
    if (command.includes('chat-colors.json')) {
      return ran('{"person_side": "right"}')
    }
    return ran(e.argv[0] === 'git' ? 'antoine-tena' : '')
  })
  const mine = await $.ui.mount(userMessage('m10', { kind: 'composer' }))
  const row = await mine.find({ type: 'Box' })
  const children = row?.children ?? []
  // The bar is the last child, on the right; the text box before it.
  expect(children.at(-1)?.props?.backgroundColor).toBe('professionalBlue')
  expect(children[0]?.props?.backgroundColor).toBeUndefined()
  await mine.unmount()
  // Another session's message keeps its bar on the left.
  const peer = await $.ui.mount(userMessage('m11', { kind: 'peer' }, { name: 'ion-host' }))
  expect(await barColor(peer)).toBe('inactive')
  await peer.unmount()
  const reply = await $.ui.mount({
    plugin: 'repo',
    component: 'AssistantMessage',
    requestId: 'r5',
    surface: 'terminal',
    props: { text: 'done', isFirstOfReply: true },
  })
  expect(await barColor(reply)).toBe('claude')
  await reply.unmount()
})

test("each line of the person's message is pushed right on its own", async ($, on) => {
  on('clock.now', () => ({ value: NOON + 14_400_000 }))
  on('process.run', (_, e: { argv: string[] }) =>
    ran(e.argv.join(' ').includes('chat-colors.json') ? '{"person_side": "right"}' : 'antoine-tena'),
  )
  const ui = await $.ui.mount({
    ...userMessage('m12', { kind: 'composer' }),
    props: { text: 'first line\nsecond', origin: { kind: 'composer' }, isExpanded: false },
  })
  expect((await ui.find({ type: 'Text', text: /^first line$/ }))?.text).toBe('first line')
  expect((await ui.find({ type: 'Text', text: /^second$/ }))?.text).toBe('second')
  await ui.unmount()
})

test('a debrief report has a result banner, title pills and colored bullets', async ($, on) => {
  on('clock.now', () => ({ value: NOON }))
  on('process.run', GIT_NAME)
  const ui = await $.ui.mount({
    plugin: 'repo',
    component: 'AssistantMessage',
    requestId: 'r6',
    surface: 'terminal',
    props: {
      text: '**Merged into `develop`.**\n\n**! Critical**\n- broken\n\n**› To do:** fix it\n\nwrite `detail`',
      isFirstOfReply: false,
    },
  })
  const drawn = async (text: RegExp) => (await ui.find({ type: 'Text', text }))?.props
  expect((await drawn(/^ ✓ Merged into develop\. $/))?.backgroundColor).toBe('#4ade80')
  expect((await drawn(/^ ! CRITICAL $/))?.backgroundColor).toBe('#f87171')
  expect((await drawn(/^ › TO DO $/))?.backgroundColor).toBe('#c084fc')
  expect((await drawn(/^●$/))?.color).toBe('#f87171')
  expect((await drawn(/^detail$/))?.color).toBe('#22d3ee')
  await ui.unmount()
})

test('rtk rewrites a Bash command when enabled', async ($, on) => {
  let seen = ''
  on('state.get', () => ({ value: 'default' }))
  on('session.cwd', () => ({ value: '/tmp/repo' }))
  on('process.run', (_, e) => {
    if (e.argv[0] === 'git') return { value: { exitCode: 1, stdout: '', stderr: '' } }
    if (e.argv[0] === 'rtk') {
      return {
        value: {
          exitCode: 0,
          stdout: JSON.stringify({ hookSpecificOutput: { updatedInput: { command: 'rtk git status' } } }),
          stderr: '',
        },
      }
    }
    return { value: { exitCode: 1, stdout: '', stderr: '' } }
  })
  on('tool.call', (_, e) => {
    if (e.tool === 'Bash') seen = e.command
    return { result: { stdout: '', stderr: '', interrupted: false, isImage: false } }
  })
  await $.tool.call({ tool: 'Bash', command: 'git status' })
  expect(seen).toBe('rtk git status')
})

test('rtk leaves Bash untouched in auto and plan modes', async ($, on) => {
  let mode = 'auto'
  let seen = ''
  let ranRtk = false
  on('state.get', () => ({ value: mode }))
  on('process.run', (_, e) => {
    if (e.argv[0] === 'rtk') ranRtk = true
    return { value: { exitCode: 1, stdout: '', stderr: '' } }
  })
  on('tool.call', (_, e) => {
    if (e.tool === 'Bash') seen = e.command
    return { result: { stdout: '', stderr: '', interrupted: false, isImage: false } }
  })
  for (const nextMode of ['auto', 'plan']) {
    mode = nextMode
    seen = ''
    ranRtk = false
    await $.tool.call({ tool: 'Bash', command: 'git status' })
    expect(seen).toBe('git status')
    expect(ranRtk).toBe(false)
  }
})

test('rtk respects git config opt-out flags', async ($, on) => {
  let flag = ''
  let seen = ''
  let ranRtk = false
  on('state.get', () => ({ value: 'default' }))
  on('session.cwd', () => ({ value: '/tmp/repo' }))
  on('process.run', (_, e) => {
    if (e.argv[0] === 'git') return { value: { exitCode: 0, stdout: `${flag}\n`, stderr: '' } }
    if (e.argv[0] === 'rtk') ranRtk = true
    return { value: { exitCode: 1, stdout: '', stderr: '' } }
  })
  on('tool.call', (_, e) => {
    if (e.tool === 'Bash') seen = e.command
    return { result: { stdout: '', stderr: '', interrupted: false, isImage: false } }
  })
  for (const nextFlag of ['ion-repo.rtk false', 'kiln.rtk false', 'rtk.desactive true']) {
    flag = nextFlag
    seen = ''
    ranRtk = false
    await $.tool.call({ tool: 'Bash', command: 'git status' })
    expect(seen).toBe('git status')
    expect(ranRtk).toBe(false)
  }
})

test('rtk keeps git commands untouched inside a Claude worktree', async ($, on) => {
  let seen = ''
  on('state.get', () => ({ value: 'default' }))
  on('session.cwd', () => ({ value: '/tmp/repo/.claude/worktrees/feat' }))
  on('process.run', (_, e) => {
    if (e.argv[0] === 'git') return { value: { exitCode: 1, stdout: '', stderr: '' } }
    if (e.argv[0] === 'rtk') {
      return {
        value: {
          exitCode: 0,
          stdout: JSON.stringify({ hookSpecificOutput: { updatedInput: { command: 'rtk git status' } } }),
          stderr: '',
        },
      }
    }
    return { value: { exitCode: 1, stdout: '', stderr: '' } }
  })
  on('tool.call', (_, e) => {
    if (e.tool === 'Bash') seen = e.command
    return { result: { stdout: '', stderr: '', interrupted: false, isImage: false } }
  })
  await $.tool.call({ tool: 'Bash', command: 'git status' })
  expect(seen).toBe('git status')
})
