# ion-repo#T-195 · Fixes that close and stay closed: `ion repo score --fix`, a fix block per rule
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — written and merged in ion-score's develop on 2026-12-22 (d51eeaa); waits for ion-score's next release ([the list](../releases/README.md#waits-for-ion-scores-next-release))
- **Opened**: 2026-10-25
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: ion-repo score ideas of 24 October 2026 (Mature tools as detectors, Rule format v2 and
  authoring, Nothing to do, One measure drives every command), made a ticket on 25 October 2026 at
  antoine's request

Planned in v0.6.0, "`ion repo fix`: more gaps closed, faster, from scripts": The code's own rules get
converters, the checks run once with a bisection on red, the options kiln-bot and the skills need; a
fresh `ion repo new` repo leaves `ion repo fix` nothing to do.

- [x] **F25** The tool that detected becomes the tool that keeps it closed: `ion repo fix` adds its
  config and its CI step when missing (ruff, zizmor, pre-commit).
- [x] **G08** A `fix` block: a converter, a ruff code, or a written recipe for Claude; `safety =
  "safe" | "unsafe"` as ruff marks its fixes.
- [x] **K12** `ion repo score --fix`: score, fix, score again, in one go.
- [x] **P02** `ion repo fix` on a fresh `ion repo new` repo changes nothing; when it does, the template is
  behind the grid.

Done on 22 December 2026:
- F25: ruff (PYTHON-LINTER closed) and zizmor (PINNED-ACTIONS, WORKFLOW-INJECTION or
  WORKFLOW-PERMISSIONS closed) get their pre-commit hook, the config written when there is none,
  and their CI step, only when the tool passes on the tree.
- G08: the scored and advice rules have a `[fix]` block, and MODERN-PYTHON (`ruff = "UP"`); the
  other rules not shown by the score have none yet. `unsafe` is said, nothing is held back:
  decided, no option for it. A `.pre-commit-config.yaml` may be created where there is none:
  decided too.
- P02: holds for a released ion-repo (`tests/test_template.py`). From a development checkout the
  template follows `@develop` on purpose, and PINNED-ACTIONS would pin it.

- [ ] The release of ion-score and its wiring in ion-repo: ion-repo#T-176's last box.
