# ion-repo#T-163 · Skills call one ion-repo command, the backlog first
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: todo — branch feat/t163-skills-one-command (2a7219c4) reviewed on 2026-12-22, not merged: see "Review of the branch"
- **Opened**: 2026-10-21
- **Effort**: L · **Owner**: @antoine-tena · **Due**: —
- **Origin**: antoine, 21 October 2026, after ion-repo#T-162: "skills should use one command line at most"

A skill that runs git, gh and file reads step by step pays each step in tokens and leaves every
output in the conversation, re-read by each later message; a ion-repo command does the mechanics in
one call and answers in a few lines. The backlog first: one full read costs about 20k tokens
here and 36k in the reference repo, and Claude read it nearly 500 times in three weeks.
- [ ] `ion repo backlog next`, `show ion-repo#T-NN`, `add`, `start`, `done`: one ticket in or out, never the
  whole file; `/repo:backlog` calls them and nothing else.
- [ ] The backlog condensed to what Claude needs (antoine, 26 October 2026: "only for Claude,
  optimize it to the max"): the thesis and appendices whose ideas are all tickets archived, each
  ticket's why in a few lines; tokens measured before and after.
- [ ] Then the mechanical skills, one command each (`merge`, `cleanup`, `worktree`, `update`);
  a skill keeps only what needs judgment.
- [ ] `test_plugins.py`: one shell command per skill at most, the skills that need judgment over
  several commands (`review`, `release`, `contribution`) listed with their reason.

Review of the branch, 22 December 2026, to fix before it merges:
- `ion repo merge` skips linters without a word: ESLint only when installed globally (not the front's
  own), ruff only with a `pyproject.toml` at the root (Django + Nuxt keeps it in `backend/`).
- Its conflict leaves the integration branch's tree in the middle of a merge: abort, then report.
- The new skills lose steps: `ion repo modernize guard` and the differences between two clones
  (`merge`), the answers given to the reminders and the `edge` channel (`update`).
- `ion repo backlog add` writes a **Session** line with one person's models into every repo's tickets.
- `ion repo update --tool` works only inside a repo.
- The backlog's condensation starts from before the renumbering of the releases (ion-repo#T-360) and
  conflicts with it: redo it from today's files. `backlog next|show|start|done` and `ion repo
  cleanup` read well and can come first, on their own.
