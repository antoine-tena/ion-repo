<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Git and versions

[The Ion standard](README.md) · [Docs](../README.md)

Branches, commits and releases.

In a terminal: `ion repo standard --theme git-versions`.

## Scored

### PROTECTED-BRANCH

The default branch can be neither force-pushed nor deleted.

A force push or a deletion erases history everyone builds on, and no one can undo it from a clone they never made.

- Applies to: github (tool)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets> (docs, checked 2026-10-26)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `BRANCH-NAMES` | Branches named with a type prefix (feat/, fix/, docs/…) | git (tool) |
| `MERGE-COMMITS` | Merges into the integration branch keep their history (no squash) | git (tool) |
| `NO-COMMIT-ON-INTEGRATION` | Never a commit on the integration branch: a branch per change | git (tool) |
| `RELEASE-NOTES` | Each release has its notes, breaking changes first | every repo |
| `RELEASES-FROM-MAIN` | Production only deploys tagged releases from main | git (tool) |
| `SMALL-COMMITS` | Small atomic commits with conventional messages | git (tool) |
