# ion-repo#T-475 · `/repo:token`: one command at a time, the account named, the key tried at once
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: todo
- **Opened**: 2026-12-10
- **Effort**: XS · **Owner**: — · **Due**: —
- **Session**: claude sonnet low · agy gemini-4-hydrogen low
- **Touches**: `plugins/repo/skills/token/`; migration no; API contract no
- **Release**: v0.5.1
- **Origin**: `/learn:distill` of 2026-12-10, a storage key set up for a site (`93913f1c`
  13:09-14:10)

Two things made one key take an hour. The person's browser was signed in to another account of
the same service than the one that holds the resource, so the page read "Page not found". Then two
commands given together were pasted at once: the hidden prompt of the first took the second as the
secret, and Bitwarden kept the text of a command. It showed only when the key was used.

- [ ] A secret of two parts (key and secret) gets one command per block, each said to be run
  alone, the next one after "done".
- [ ] With the link, the skill names the account to be signed in to when the service has several.
- [ ] As soon as the person says it is done, the key is tried with a harmless read; a value that
  starts like a command is said to be a wrong paste, without printing it.

## Files
- `plugins/repo/skills/token/SKILL.md`: edit.

## Done when
The skill's steps carry the three points. The hidden prompt's own checks are ion-repo#T-371.
