---
name: modernize
description: Close the Ion standard's gaps that need judgment (type, test, fix) one by one from `ion repo score --roadmap`, proof by `--rule ID`, a commit per gap. Only the standard's: strictness beyond it is /repo:tighten. Use to modernize, raise the score or work the roadmap.
disable-model-invocation: true
argument-hint: "[RULE-ID]"
---

Gap asked for: `$ARGUMENTS`; otherwise the first item of the roadmap. Talk to the user in their
language. The Ion standard's gaps only: lint, typing, error handling and constants beyond what it lists are
`/repo:tighten`'s whole-repo pass. Scripts close what they can first: if `ion repo score` lists gaps fixed by `ion repo fix`,
offer to run it before anything else (no token spent). The whole roadmap unattended, a pull request
per gap, is `ion repo modernize run`: theirs to start in their terminal, never yours.

1. A branch in its worktree (`/repo:worktree`, `chore/modernize-<rule-id>` in lowercase), then
   `ion repo score --roadmap --json` there (with `--budget 2h` when the session is counted): one
   document, each item with its context pack (why, recipe, passing example, the repo's own, the
   places with their lines, the proof), in the order to work them. Follow the recipe; do not
   re-read the rule or explore the repo, open a file only to change it and what it calls. Tell the
   user the chosen item's `summary` in their language. Items in `batches`: one batch at a time.
   An ion-score without packs (0.1.2) refuses `--budget` and prints the plain list: then read the rule with
   `ion repo standard <ID>` and open only the places quoted.
   An item whose `ion repo fix` commit broke a check names its log: its first line gives the branch
   the commit waits on; cherry-pick it, make the check green again, and that is the gap closed.
2. **To confirm** (an approximate detector): look at each place once. A real gap stays in the
   list; a false positive is dismissed for good, with the user's yes:
   `ion repo waive <ID> --paths <file> --permanent --reason "false positive: <why, in a few words>"`.
   It never comes back, and counts as a false positive of the rule. Once the places are judged,
   `ion repo modernize verdict <ID> --confirmed <N> --dismissed <M>` shows the one line that would
   tell ion-repo how the detector did; ask the user, and only on their yes run it again with `--yes`.
3. **A product decision** (an item whose `risk` is `decision`, behaviour a user sees, data kept or dropped, an API that changes, a
   name the team chose): stop and ask; do not guess.
4. **Safety net first**: when the code you are about to change has no test that runs it, write
   characterization tests that pin what it does today (old repos break when modernized blind),
   run them green, commit them on their own (`test: …`).
5. The change, as small as closes the gap. Merging duplicates: check each difference between the copies first;
   when nothing depends on it (callers, tests, API contract), drop it instead of making it a
   parameter (a separator `' '` or `'; '` nobody reads is not an option worth keeping). Then the repo's checks (`ion repo check`, or the commands
   its `CLAUDE.md` gives) and `ion repo score --rule <ID>`: it must pass and the checks stay green;
   otherwise fix or undo, never leave half of it. One commit per gap
   (`refactor: …` or `fix: …`, the rule ID in the body), with the ticket closed if `--write` made
   one. Then log its cost, measured by the script:
   `ion repo modernize log --rule <ID> --pattern "<the technique in a few words>"`, no path nor
   name of the project; if `ion repo modernize stats --rule <ID>` already lists the same
   technique, reuse its words exactly, so that a fix made twice shows as one.
6. Next item, or stop when the user says so or the session's budget is spent. At the end:
   `ion repo score` before and after, the gaps closed, the ones dismissed, what is left. A converter
   candidate (a fix made twice, `ion repo modernize stats`): `ion repo modernize propose` shows what
   would be sent, run it with `--yes` only after the user's yes. Then `/repo:merge`.
