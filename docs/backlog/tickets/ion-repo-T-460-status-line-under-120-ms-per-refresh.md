# ion-repo#T-460 · Status line under 120 ms per refresh
- **Type**: improvement
- **Priority**: 🟠 high
- **Status**: to verify — branch perf/t460-statusline-120ms, since 2026-12-01
- **Opened**: 2026-12-01
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: no backend; migration no; API contract no; plugins/repo/scripts/statusline.py, tests/test_statusline.py
- **Release**: —
- **Origin**: measured on 2026-12-01 (before commit ed7c6a0)

`plugins/repo/scripts/statusline.py` runs every 5 s per session (`refreshInterval` 5). Measured
before ed7c6a0: about 0.3 s CPU per run, about 24 % of a core for 4 sessions. Cost by part:
16 git calls about 110 ms (status 25-38 ms, `rev-list --count` 10-13 ms, the others 2-7 ms each,
mostly fork cost); Python start and imports about 65 ms; `ss -ltnpH` 28-50 ms; `tracked_secrets`
about 50 ms (`ls-files` then 10,941 `re.search`); `pgrep -x claude` 16-44 ms; argparse about
30 ms; backlog 13 ms.

Commit ed7c6a0 (`perf(statusline): cache what has not changed`, same day) already did part of
it: git answers kept until refs, HEAD or index move, one `for-each-ref`, one `config`, `ss`
shared every 30 s, `/proc` instead of `pgrep`, `tracked_secrets` memoized on the index (its
message says about 140 ms). Start by measuring develop, then take what remains, in this order:

- [x] Measure first: `/usr/bin/time -v` on 20 runs in annski (a local copy, same JSON on
  stdin as Claude Code sends), CPU and wall time, before and after, both in the commit message.
- [x] `ss` and the claude process scan cached 30-60 s, shared by sessions, like the CI cache.
- [x] `tracked_secrets` recomputed only when `.git/index` changes (check ed7c6a0 covers it; one
  regex built once instead of 10,941 `re.search` if still slow).
- [x] Remaining `config --get` and `rev-parse --verify` merged into one call each; what only moves
  between two commits (worktree list, CI notes, unmerged branches) cached on HEAD and refs.
- [x] Python start: argparse and heavy imports only on the paths that need them (`--scan`,
  options), not on the 5-second refresh.
- [x] Nothing lost on display: same output on the same state (test comparing before and after
  rendering on a fixture repo in `tests/test_statusline.py`).
- [ ] Out of scope: a rewrite in Rust (a few ms), a decision to take after this ticket's numbers.

**Files**:
- `plugins/repo/scripts/statusline.py`: edit
- `tests/test_statusline.py`: test (cache invalidation on commit, on index change, on 60 s expiry)

**Done when**: about 120 ms CPU per run on annski, measured before and after with
`/usr/bin/time`; display identical; tests green.
