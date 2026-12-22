# ion-repo#T-386 · Sessions named on their own: at the branch, then at the ticket
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — since 2026-12-22 the names and Claude Code's title are on develop; left: ion-learn's box, in its repo
- **Opened**: 2026-10-30
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: the user, 2026-10-30: which Ion tool should rename Claude sessions? ion-repo, not
  ion-learn (ion-learn rereads finished sessions, on request: too late and too rare for a name that serves
  while the session lives and to resume it; it reads the names, it does not give them)

ion-repo#T-344 names a session only when someone runs `ion repo pause`, and left the rest to Claude Code's
`/rename` and its automatic title. Most sessions end unnamed by us, though ion-repo already knows
what each one works on: `suggested_names()` in `src/ion_repo/pause.py` draws a name from the branch,
the ticket in progress and the last commit, with no call to the model (no token spent).
- [x] When `/repo:worktree` creates the branch, the session takes the branch made readable as its
  name; when `/repo:backlog start ion-repo#T-NN` runs, it becomes `ion-repo#T-NN: <title>`. A session left on the
  integration branch keeps Claude Code's own title.
- [x] A name the user gave (`/rename`, `ion repo pause "<name>"`) is never overwritten.
- [x] Where the name lives, decided first: `/rename` appends
  `{"type":"custom-title","customTitle":…,"sessionId":…}` to the session's transcript (seen
  on 2026-10-30, beside Claude Code's `ai-title` lines), an undocumented format written by the
  live process. Either a supported way for a hook or a command to set that title exists, or
  ion-repo keeps its own name in `~/.local/state/ion-repo/sessions/<id>.json` (as `ion repo pause` does) and
  shows it in its status line and the list at session start, Claude Code's title untouched.
- [ ] (ion-learn's repo) ion-learn's `/learn:distill` offers the sessions by these names.
- [x] Claude Code's own title too: since then its hooks documentation gives `sessionTitle`, output of
  `SessionStart` and `UserPromptSubmit`, with the same effect as `/rename` (read on 2026-12-22). The
  next prompt could set it from the kept name; a title equal to that name is ours, any other one the
  person's, never overwritten.

Done on 2026-12-22: the titles given are noted in the session's record (`titles`), so that the
`custom-title` Claude Code writes from them still counts as ion-repo's. Tested with the payloads
the documentation gives, not in a live Claude Code session.

Decided: ion-repo keeps its own file. A subagent shares its parent's session id and names
nobody: the hooks see its `agent_id` (a command it runs does not). `PreToolUse` notes the branch
of its `ion repo worktree`, which `auto_name` then skips; `PostToolUse` skips the tickets it
starts. Not seen: a worktree command hidden in a script file, or run with the plugin off.
