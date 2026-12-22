# ion-repo#T-58 · A public roadmap on GitHub Projects
- **Type**: idea
- **Priority**: 🟡 normal
- **Status**: blocked — waiting for antoine (urgent.md); code on feat/t58-t350-project-and-metrics
- **Opened**: 2026-10-16
- **Effort**: M · **Owner**: @antoine-tena · **Due**: —
- **Origin**: growth review, 16 October 2026

Contributors and users want to see where ion-repo goes and to weigh in, without reading a Markdown
file.
- [x] `ROADMAP.md` and `ROADMAP.fr.md`, linked from the READMEs: the milestones by hand, the
  releases drawn from `## 🚀 Releases` by `scripts/roadmap.py`, held to it by `tests/test_docs.py`
  (25 October 2026).
- [ ] `docs/backlog/` published one way to a GitHub Project (one card per ticket, release as a
  field) by a workflow at each push on `develop`. Code in (`scripts/project_sync.py`,
  `.github/workflows/project.yml`, tested on stubbed answers and `--dry-run`), never run against
  GitHub. Left: antoine's Project, token and secret (`urgent.md`), then a first run checked.
- [ ] Discussions (already enabled) with categories: ideas, the grid (a rule to add or to
  challenge), show and tell, questions; linked from the README and from `/repo:report`. Done:
  linked from `/repo:report`. Left: the `The grid` category (`urgent.md`; the three others
  exist), the README link.
