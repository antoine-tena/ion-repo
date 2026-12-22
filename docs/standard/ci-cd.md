<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# CI and CD

[The Ion standard](README.md) · [Docs](../README.md)

What runs on each change, and with which rights.

In a terminal: `ion repo standard --theme ci-cd`.

## Scored

### CI-PRESENT

A continuous integration runs on each change.

Checks that only run on one laptop stop running.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule CI-PRESENT`
- Source: <https://docs.github.com/en/actions/get-started/continuous-integration> (docs, checked 2026-10-20)
- Source: <https://github.com/ossf/scorecard/blob/main/docs/checks.md> (advisory, checked 2026-10-20)

### LINT-IN-CI

The CI runs the linter.

A rule only the author's editor checks is a suggestion.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule LINT-IN-CI`
- Source: <https://docs.astral.sh/ruff/linter/> (docs, checked 2026-10-20)
- Source: <https://eslint.org/docs/latest/use/getting-started> (docs, checked 2026-10-20)

### PULL-REQUEST-TARGET

No `pull_request_target` workflow, or one that never runs the pull request's code.

`pull_request_target` runs with the repo's secrets; checking out the fork's code there hands them over.

- Applies to: github-actions (tool)
- Found: by a script that flags places, each one confirmed by a reader
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/> (advisory, checked 2026-10-20)
- Source: <https://github.com/ossf/scorecard/blob/main/docs/checks.md> (advisory, checked 2026-10-20)

### WORKFLOW-INJECTION

No untrusted event text expanded inside a workflow script.

A pull request title is attacker-controlled: expanded into `run:`, it becomes code with the workflow's secrets.

- Applies to: github-actions (tool)
- Found: by a script
- Closed: `ion repo fix --rule WORKFLOW-INJECTION`
- Source: <https://securitylab.github.com/resources/github-actions-untrusted-input/> (advisory, checked 2026-10-20)
- Source: <https://docs.github.com/en/actions/reference/security/secure-use> (docs, checked 2026-10-20)

### WORKFLOW-PERMISSIONS

Each workflow sets the permissions of its token.

A workflow token gets what it was given; the default is often write access to the whole repo.

- Applies to: github-actions (tool)
- Found: by a script
- Closed: `ion repo fix --rule WORKFLOW-PERMISSIONS`
- Source: <https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/controlling-permissions-for-github_token> (docs, checked 2026-10-20)
- Source: <https://github.com/ossf/scorecard/blob/main/docs/checks.md> (advisory, checked 2026-10-20)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `FAST-CI` | The full CI runs in under ten minutes; a flaky test is quarantined | every repo |
