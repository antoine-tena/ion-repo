// Draws a colored bar beside each message of the chat: blue for the person, Claude's color for
// Claude, each under its name; gray for what came from elsewhere (another session, a task, a
// schedule), with its name. Colors are theme keys, so a custom theme (`/theme`) changes them.
// Names come from ~/.claude/chat-names.json (`/repo:names`), else git's user.name and "Claude";
// its `others` renames what came from elsewhere, each under its own name by default. The color
// of what came from elsewhere is `others` in ~/.claude/chat-colors.json (`/repo:color`), a
// #rrggbb outside the theme: the theme has no key of its own for it, and `inactive` grays all
// of Claude Code. Its `person_side`, `"right"`, moves the person's messages to the right, bar on
// the right and text aligned right, as in a messenger app; Claude's and the gray ones stay left.
// The time beside the name is when the message was first drawn: neither the props nor
// `$.session.messages` carry the message's own time, so a resumed session shows the resume's.
import type { Register } from 'claude-code'

type Origin = { kind: string; server?: string; plugin?: string }
type Names = {
  person: string
  claude: string
  others: Record<string, string>
  othersColor: string
  personRight: boolean
}
type Run = { exitCode: number; stdout: string }

const PERSON_KINDS = new Set(['unclassified', 'composer', 'bridge', 'sdk'])
const NAMES_FILE = '"$HOME/.claude/chat-names.json"'
const COLORS_FILE = '"$HOME/.claude/chat-colors.json"'
const OTHERS_COLOR = 'inactive'
const HEX = /^#[0-9a-fA-F]{6}$/
const RTK_GIT = /\brtk\s+git\b/
const BOOL_FALSE = /^(false|no|off|0)$/i
const BOOL_TRUE = /^(true|yes|on|1)$/i

const rtkDisabled = (stdout: string): boolean => {
  const flags = new Map<string, string>()
  for (const line of stdout.split('\n')) {
    const space = line.indexOf(' ')
    if (space !== -1) {
      flags.set(line.slice(0, space), line.slice(space + 1).trim())
    }
  }
  return (
    BOOL_FALSE.test(flags.get('ion-repo.rtk') ?? '') ||
    BOOL_FALSE.test(flags.get('kiln.rtk') ?? '') ||
    BOOL_TRUE.test(flags.get('rtk.desactive') ?? '')
  )
}
// Names read again after this long, so a change by `/repo:names` shows without a restart.
const NAMES_TTL_MS = 10_000

const firstSeen = new Map<string, number>()
let names: { at: number; value: Promise<Names> } | undefined
// The last git user.name read: a run that fails now and then (empty output, non-zero code)
// would otherwise leave the person's messages without a name until the next reading.
let lastGitName = ''

const MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']

// HH:MM today, "2 nov. 21:11" another day.
const clockTime = (ms: number, nowMs: number): string => {
  const at = new Date(ms)
  const today = new Date(nowMs)
  const time = `${String(at.getHours()).padStart(2, '0')}:${String(at.getMinutes()).padStart(2, '0')}`
  return at.toDateString() === today.toDateString()
    ? time
    : `${at.getDate()} ${MONTHS[at.getMonth()]} ${time}`
}

const seenAt = async (now: () => Promise<number>, id: string): Promise<string> => {
  const current = await now()
  if (!firstSeen.has(id)) {
    firstSeen.set(id, current)
  }
  return clockTime(firstSeen.get(id) as number, current)
}

const output = (result: Run): string => (result.exitCode === 0 ? result.stdout.trim() : '')

const chosen = (text: string): Record<string, unknown> => {
  try {
    const parsed = JSON.parse(text)
    return typeof parsed === 'object' && parsed !== null ? parsed : {}
  } catch {
    return {}
  }
}

const named = (value: unknown, fallback: string): string =>
  typeof value === 'string' && value.trim() !== '' ? value.trim() : fallback

const renamed = (value: unknown): Record<string, string> =>
  typeof value === 'object' && value !== null
    ? Object.fromEntries(
        Object.entries(value).flatMap(([from, to]) =>
          typeof to === 'string' && to.trim() !== '' ? [[from, to.trim()]] : [],
        ),
      )
    : {}

const toNames = (file: string, colors: string, gitName: string): Names => {
  const choice = chosen(file)
  const look = chosen(colors)
  const color = look.others
  return {
    person: named(choice.person, gitName),
    claude: named(choice.claude, 'Claude'),
    others: renamed(choice.others),
    othersColor: typeof color === 'string' && HEX.test(color.trim()) ? color.trim() : OTHERS_COLOR,
    personRight: look.person_side === 'right',
  }
}

// The debrief report, made to be scanned: the result on a green banner, each part's title in a
// pill of its color, its bullets marked in the same color. A part ends at a blank line.
const RESULT_COLOR = '#4ade80'
const PART_COLORS: Record<string, string> = { '·': '#60a5fa', '!': '#f87171', '›': '#c084fc', '×': '#fb923c' }
const CODE_COLOR = '#22d3ee'
const PILL_TEXT = '#0b0f14'
const PART_TITLE = /^\*\*([·!›×]) (.+?)\s*:?\s*\*\*\s*(.*)$/
const RESULT = /^\*\*([^*].*)\*\*$/
const BULLET = /^(-|\d+\.) (.*)$/
const INLINE = /(`[^`]+`|\*\*.+?\*\*)/

type Line =
  | { kind: 'result'; text: string }
  | { kind: 'title'; sign: string; label: string; text: string; color: string }
  | { kind: 'bullet'; mark: string; text: string; color?: string }
  | { kind: 'text'; text: string }

const isReport = (text: string): boolean => text.split('\n').some(line => PART_TITLE.test(line))

// A fenced block stays a string, left to Markdown.
const reportBlocks = (text: string): (Line[] | string)[] => {
  let color: string | undefined
  const parsed = (line: string): Line => {
    const title = PART_TITLE.exec(line)
    if (title) {
      const [, sign = '', label = '', rest = ''] = title
      color = PART_COLORS[sign] as string
      return { kind: 'title', sign, label, text: rest, color }
    }
    const result = RESULT.exec(line)
    if (result) {
      return { kind: 'result', text: (result[1] as string).replaceAll('`', '') }
    }
    const bullet = BULLET.exec(line)
    if (bullet) {
      const [, mark = '', rest = ''] = bullet
      return { kind: 'bullet', mark: mark === '-' ? '●' : mark, text: rest, color }
    }
    color = line.trim() === '' ? undefined : color
    return { kind: 'text', text: line }
  }
  return text
    .split(/(^```[\s\S]*?^```$)/m)
    .map(block => (block.startsWith('```') ? block : block.replace(/^\n|\n$/g, '').split('\n').map(parsed)))
}

const sender = (origin: Origin, from?: { name?: string }): string | null => {
  if (PERSON_KINDS.has(origin.kind)) {
    return null
  }
  return from?.name ?? origin.plugin ?? origin.server ?? origin.kind
}

export const register: Register = on => {
  const currentNames = async (now: number, read: () => Promise<Names>): Promise<Names> => {
    if (names === undefined || now - names.at > NAMES_TTL_MS) {
      names = { at: now, value: read() }
    }
    return names.value
  }

  const readNames = (run: (argv: string[]) => Promise<Run>): Promise<Names> =>
    Promise.all([
      run(['sh', '-c', `cat ${NAMES_FILE} 2>/dev/null`]).then(output, () => ''),
      run(['sh', '-c', `cat ${COLORS_FILE} 2>/dev/null`]).then(output, () => ''),
      run(['git', 'config', 'user.name']).then(output, () => ''),
    ]).then(([file, colors, gitName]) => {
      lastGitName = gitName === '' ? lastGitName : gitName
      return toNames(file, colors, lastGitName)
    })

  on('ui.render', { component: 'UserMessage' }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const name = sender(e.props.origin, e.props.from)
    const time = await seenAt(() => $.clock.now(), e.requestId)
    const chosenNames = await currentNames(await $.clock.now(), () =>
      readNames(argv => $.process.run(argv)),
    )
    const label = name === null ? chosenNames.person : (chosenNames.others[name] ?? name)
    const color = name === null ? 'professionalBlue' : chosenNames.othersColor
    const right = name === null && chosenNames.personRight
    const bar = <Box width={1} backgroundColor={color} />
    const nameText = label === '' ? null : (
      <Text bold color={color}>{label}</Text>
    )
    const timeText = <Text dimColor>{time}</Text>

    return (
      <Box flexDirection="row" marginTop={1}>
        {right ? null : bar}
        <Box
          flexDirection="column"
          flexGrow={1}
          marginLeft={right ? 0 : 1}
          marginRight={right ? 1 : 0}
        >
          <Box flexDirection="row">
            {right ? timeText : nameText}
            <Box flexGrow={1} />
            {right ? nameText : timeText}
          </Box>
          {right ? (
            // Each line pushed right on its own: Text has no alignment of its own.
            e.props.text.split('\n').map((line, index) => (
              <Box key={index} flexDirection="row" justifyContent="flex-end">
                <Text>{line === '' ? ' ' : line}</Text>
              </Box>
            ))
          ) : (
            <Text dimColor={name !== null}>{e.props.text}</Text>
          )}
        </Box>
        {right ? bar : null}
      </Box>
    )
  })

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    if (e.props.isSummary === true) {
      return next(e)
    }
    const { Box, Markdown, Text } = $.ui.resolve(e)
    const label = e.props.isFirstOfReply
      ? (await currentNames(await $.clock.now(), () => readNames(argv => $.process.run(argv))))
          .claude
      : null
    const time = e.props.isFirstOfReply ? await seenAt(() => $.clock.now(), e.requestId) : null

    return (
      <Box flexDirection="row" marginTop={e.props.isFirstOfReply ? 1 : 0}>
        <Box width={1} backgroundColor="claude" />
        <Box flexDirection="column" flexGrow={1} marginLeft={1}>
          {label === null ? null : (
            <Box flexDirection="row">
              <Text bold color="claude">{label}</Text>
              <Box flexGrow={1} />
              <Text dimColor>{time}</Text>
            </Box>
          )}
          {!isReport(e.props.text) ? (
            <Markdown text={e.props.text} />
          ) : (
            reportBlocks(e.props.text).map((block, index) => {
              if (typeof block === 'string') {
                return <Markdown key={index} text={block} />
              }
              const inline = (text: string) =>
                text.split(INLINE).map((piece, at) =>
                  piece.startsWith('`') ? (
                    <Text key={at} bold color={CODE_COLOR}>{piece.slice(1, -1)}</Text>
                  ) : piece.startsWith('**') ? (
                    <Text key={at} bold>{piece.slice(2, -2)}</Text>
                  ) : (
                    piece
                  ),
                )
              return (
                <Box key={index} flexDirection="column">
                  {block.map((line, row) =>
                    line.kind === 'result' ? (
                      <Box key={row} flexDirection="row">
                        <Text bold color={PILL_TEXT} backgroundColor={RESULT_COLOR}>{` ✓ ${line.text} `}</Text>
                      </Box>
                    ) : line.kind === 'title' ? (
                      <Box key={row} flexDirection="row">
                        <Box flexShrink={0}>
                          <Text bold color={PILL_TEXT} backgroundColor={line.color}>
                            {` ${line.sign} ${line.label.toUpperCase()} `}
                          </Text>
                        </Box>
                        {line.text === '' ? null : (
                          <Box marginLeft={1} flexShrink={1}>
                            <Text>{inline(line.text)}</Text>
                          </Box>
                        )}
                      </Box>
                    ) : line.kind === 'bullet' ? (
                      <Box key={row} flexDirection="row" paddingLeft={1}>
                        <Box flexShrink={0} marginRight={1}>
                          <Text bold color={line.color}>{line.mark}</Text>
                        </Box>
                        <Box flexShrink={1}>
                          <Text>{inline(line.text)}</Text>
                        </Box>
                      </Box>
                    ) : (
                      <Text key={row}>{line.text === '' ? ' ' : inline(line.text)}</Text>
                    ),
                  )}
                </Box>
              )
            })
          )}
        </Box>
      </Box>
    )
  })

  // Condenses Bash output through rtk without starting Python (`rtk.py` stays for relays).
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const mode = await $.state.get({ plugin: 'engine', key: 'mode' }).catch(() => undefined)
    if (mode === 'auto' || mode === 'plan') {
      return next(e)
    }
    const cwd = await $.session.cwd()
    const config = await $.process
      .run([
        'git',
        '-C',
        cwd,
        'config',
        '--get-regexp',
        '^(ion-repo\\.rtk|kiln\\.rtk|rtk\\.desactive)$',
      ])
      .catch(() => ({ exitCode: 1, stdout: '' }))
    if (config.exitCode === 0 && rtkDisabled(config.stdout)) {
      return next(e)
    }
    const raw = JSON.stringify({ tool_name: 'Bash', tool_input: { command: e.command }, cwd })
    const rewrite = await $.process
      .run(['rtk', 'hook', 'claude'], { stdin: raw })
      .catch(() => ({ exitCode: 1, stdout: '' }))
    if (rewrite.exitCode !== 0) {
      return next(e)
    }
    const specific = chosen(rewrite.stdout).hookSpecificOutput
    if (typeof specific !== 'object' || specific === null) {
      return next(e)
    }
    const updated = (specific as Record<string, unknown>).updatedInput
    if (typeof updated !== 'object' || updated === null) {
      return next(e)
    }
    const command = (updated as Record<string, unknown>).command
    if (typeof command !== 'string') {
      return next(e)
    }
    const inClaudeWorktree = `${cwd}/`.includes('/.claude/worktrees/')
    if (inClaudeWorktree && RTK_GIT.test(command)) {
      return next(e)
    }
    return next({ ...e, command })
  }).catch((_, e, next) => next(e))
}
