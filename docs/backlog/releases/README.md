# Releases

A candidate every two days, about 4 of its 7 session-hours planned, the rest margin. The launch of
11 November 2026 is cancelled and has no new date (antoine, 30 October 2026: a few more months of
work on his machine first), so no release below carries a date. Every open ticket has its release and is listed under it, the
1,070 [kiln score ideas](../kiln-score-the-thesis.md) included: each became a box of a ticket (a ticket of its own, or the existing ticket
it extended; those of the grid moved to ion-score on 13 December 2026, [moved.md](../moved.md)) in the release it was planned in (antoine, 25 October
2026: everything a ticket, in one format, in its place). A milestone takes its minor in the release
that reaches it, so the work leading to it carries the minor before: the organisation view of v0.9.0
ships as v0.8.x. The road to the grid's other milestones (every common stack, any CI) is in
ion-score's own backlog, with its tickets. The launch's releases (v0.5.0 to v0.5.4) keep their order:
they are what a launch needs, whenever it comes, and what comes after them is written for after it.
Once antoine sets a date, they are dated back from it, and he may move other releases ahead of them. The public view of this plan is
[`ROADMAP.md`](../../../ROADMAP.md), drawn from these files by `scripts/roadmap.py`.

## Waits for ion-score's next release

The one list, for every ticket (0.1.2 is what ion-repo runs on; nothing here can be done before the
release). First raise `ion-score>=` in `pyproject.toml` and `uv.lock`, then each row; a ticket's own
file has the detail.

| Ticket | In ion-score | Then, in ion-repo |
|---|---|---|
| ion-repo#T-176 | merged | the options of `fix` in `docs/reference.md` and `README.md`; `scripts/standard_pages.py`, `scripts/screenshots.py`; `keepers.run_tool` stubbed in `tests/test_bot.py`; `bot.body` may reuse `pull_request.body` |
| ion-repo#T-195 | merged | `score --fix`, the `[fix]` blocks and the tools kept, in the same documents |
| ion-repo#T-346 | merged | nothing to write: the report says "the Ion standard" by itself; the box ticked but for the launch texts |
| ion-repo#T-154 | merged | the README section "Show your score" (its text is in the ticket), `--badge --json` and `--endpoint` in `docs/reference.md` |
| ion-repo#T-116 | merged | the `ui.is_styled(sys.stderr)` branch of `cli.main` dropped |
| ion-repo#T-192 | merged | `scripts/standard_pages.py` for `CONTEXT-BUDGET` |
| ion-repo#T-454 | merged | "With an ion-score newer than 0.1.2" dropped from `docs/reference.md`, the ticket closed |
| ion-repo#T-202 | merged | `ion repo score --for-claude` tried from here; decide if `ion repo modernize run` takes the planned order and the packs |
| ion-repo#T-206 | merged | one real `--write-issues` on a test repo, with antoine's yes; `glab` never tried for real |
| ion-repo#T-194 | to write (I11: a rule that counts from a later version) | the rules announced before they count |
| ion-repo#T-220 | to write (the labelled corpus, ion-score#T-30) | precision and recall in the quality sheet |
| ion-repo#T-354 | to write (TE19 `PARALLEL-TESTS` promoted) | the box ticked |
| ion-repo#T-144 | to write (the four rules on faster checkers) | the pages of the standard redrawn |

## Shipped: v0.4.0 to v0.4.10
- v0.4.0 · kiln speaks English: promoted on Mon 19 Oct, the milestone decided by antoine
  (⚠ breaking, all converted by `kiln update`).
- v0.4.1 · The grid, as data: `kiln grid`, 105 drafts from the reference repo.
- v0.4.2 · Any repo scored against the best, in seconds: ion-repo#T-125, ion-repo#T-46, ion-repo#T-157.
- v0.4.3 · What a script can fix, fixed by script: ion-repo#T-126, ion-repo#T-127, ion-repo#T-128.
- v0.4.4 · The rest handed to Claude: ion-repo#T-129, ion-repo#T-161, and most of ion-repo#T-130 (the template's gaps
  closed), promoted on Wed 21 Oct.
- v0.4.5 · Cheaper sessions, CI only at the release: promoted on Fri 23 Oct, with the outside
  fixes #54 to #56 (thanks @NathanBarrachin). Its planned theme slipped: ion-repo#T-90's rest moved to
  v0.4.11, ion-repo#T-130's proof to v0.5.0, ion-repo#T-160 to v0.6.23.
- v0.4.6 · Every issue closed, adoption at full strength: promoted on Mon 26 Oct (urgent, on
  antoine's request: no repo of the code folder runs candidates since they all follow `beta`),
  `kiln adopt` at the level of `kiln new`, #42 to #44 and #58 to #60.
- v0.4.7 to v0.4.9 · pnpm 11 in repos kiln did not make: promoted on Mon 26 Oct, three fixes
  outside the plan (a front without a lockfile, build scripts `allowBuilds` does not list, in
  `kiln install` then in `kiln ci` and the workflows); the planned releases moved by three numbers.
- v0.4.10 · Every gap seen, wherever the code lives: promoted on Fri 30 Oct.
- v0.4.12 · The `kiln` alias fixed, urgent on antoine's request (1 Nov): its notice said once,
  the Homebrew formula keeping `kiln`; cut from v0.4.11 with these two fixes only, the planned
  releases moved by one number.
