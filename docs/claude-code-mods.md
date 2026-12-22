# Claude Code mod API reference

Reference for Claude Code function-hook mods (`plugins/repo/hooks/chat.tsx`), verified against
Claude Code 2.1.354 (`claude-code.d.ts`, `claude plugin test`, `claude plugin validate`).

## Registration

A mod is listed under `"modules"` in `hooks/hooks.json` and exports `register`:

```ts
import type { Register } from 'claude-code'

export const register: Register = on => {
  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    return next(e)
  })
}
```

`claude plugin validate <plugin-dir>` typechecks the module and lists every event it hooks and
every `$` method it calls.

## Events

| Event | Input `e` | Return / `next(e)` | Notes |
|---|---|---|---|
| `ui.render` | `{ component, props, requestId, surface }` | Render element or `next(e)` | `UserMessage` (`text`, `origin`, `from?`), `AssistantMessage` (`text`, `isFirstOfReply`, `isSummary?`) |
| `tool.call` | `{ tool, ...args, tool_use_id?, agentId? }` | `next({ ...e, ... })` or `{ deny }` | Runs before `PreToolUse` and `tool.check`. Rewrites tool arguments (`Bash` has `e.command`). |
| `tool.check` | `{ tool, input, tool_use_id?, agentId?, ceiling?, approver?, isReadOnly? }` | `{ decision: 'allow' \| 'ask' \| 'deny', reason? }` | `e` is pinned (cannot rewrite input). `reason` is shown to the model on `deny`. Add `.catch(() => ({ decision: 'deny' }))` on guards. |
| `classic.PreToolUse` | `ToolCallEnvelope` (`{ tool, ...args }`) | `{ allow: true } \| { ask } \| { deny }` + `updatedInput?`, `additionalContext?` | Wraps non-managed settings/plugin `PreToolUse` hooks (`core` = `next(e)`). |
| `session.start` | `{ cwd, ... }` | `{ cwd }` | Cannot return `additionalContext`; use `classic.SessionStart` for `additionalContext`. |
| `prompt.submit` | `{ text, ... }` | `{ text, context? }` or `{ drop }` | `context` is `string[]` added to the prompt; `classic.UserPromptSubmit` carries `additionalContext` (no `systemMessage`). |

## Engine handle (`$`)

- `$.process.run(argv, init?)`: runs `argv` directly (no shell; git runs with repo hooks off).
  `init` accepts `{ cwd?, env?, stdin?, timeoutMs? }`. Resolves to
  `{ exitCode, stdout, stderr, isStdoutTruncated, isStderrTruncated }`. Rejects if the executable
  cannot start (e.g. missing binary).
- `$.fs`: `read(path, { as?, offset?, length? })`, `write(path, data, options?)`, `stat(path)`,
  `exists(path)`, `list(path)`, `remove(path)`, `rename(from, to)`.
- `$.session`: `cwd()`, `root()`, `repo()`, `id()`, `model()`, `turns()`, `surfaces()`,
  `usage()`, `info()`, `messages()`.
- `$.state.get({ plugin: 'engine', key: 'mode' })`: reads the current permission mode (`'default'`,
  `'plan'`, `'auto'`, etc.).
- `$.vcs`: `detect({ path })`, `diff({ path, ... })`.
- `$.clock.now()`: current epoch milliseconds.
- `$.ui.resolve(e)`: resolves `{ Box, Text, Markdown, ... }` for `e.surface`.

## Testing with `claude plugin test`

`claude plugin test <plugin-dir>` runs every `*.test.ts` / `*.test.tsx` file under the plugin
directory in a child of the `claude` binary:

```ts
import { expect, test } from 'claude-code/testing'

test('example', async ($, on) => {
  on('state.get', () => ({ value: 'default' }))
  on('process.run', (_, e) => ({ value: { exitCode: 0, stdout: '', stderr: '' } }))
  on('tool.call', (_, e) => ({ result: { stdout: '', stderr: '', interrupted: false, isImage: false } }))

  await $.tool.call({ tool: 'Bash', command: 'git status' })
})
```

Rules for `claude plugin test`:
- Register **all** `on(...)` handlers **before** the first `await $...` or `$.ui.mount(...)` call
  in a test; calling `on(...)` after `$` has been invoked throws `TypeError`.
- Handlers for `$` queries (`clock.now`, `process.run`, `session.cwd`, `state.get`) return
  `{ value: ... }`.
- Handlers for `tool.call` return `{ result: ... }` or `{ deny: ... }`.
