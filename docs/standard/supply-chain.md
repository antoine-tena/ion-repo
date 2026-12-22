<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Supply chain

[The Ion standard](README.md) · [Docs](../README.md)

Dependencies, images and actions written by others.

In a terminal: `ion repo standard --theme supply-chain`.

## Scored

### DEPENDABOT-ALERTS

Dependabot alerts and security updates are on.

A known vulnerability in a dependency is said the day it is published, with the pull request that fixes it.

- Applies to: github (tool)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.github.com/en/code-security/dependabot/dependabot-alerts/about-dependabot-alerts> (docs, checked 2026-10-26)

### DEPENDENCY-UPDATES

Dependency updates proposed by Dependabot or Renovate.

Versions are delegated: a bot proposes each update, ion-repo only checks it is in place and well set.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule DEPENDENCY-UPDATES`
- Source: <https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference> (docs, checked 2026-10-19)

### IMAGES-BY-DIGEST

Container base images pinned by digest.

A tag can point to another image tomorrow; a digest cannot.

- Applies to: containers (tool)
- Found: by a script
- Closed: `ion repo fix --rule IMAGES-BY-DIGEST`
- Source: <https://docs.docker.com/build/building/best-practices/> (docs, checked 2026-10-20)
- Source: <https://github.com/ossf/scorecard/blob/main/docs/checks.md> (advisory, checked 2026-10-20)

### LOCKED-DEPENDENCIES

Every dependency manifest has its lockfile committed next to it.

Without a lockfile, each install resolves anew: CI, teammates and production run different code.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule LOCKED-DEPENDENCIES`
- Source: <https://docs.astral.sh/uv/concepts/projects/layout/> (docs, checked 2026-10-19)
- Source: <https://pnpm.io/git> (docs, checked 2026-10-19)
- Source: <https://pip.pypa.io/en/stable/topics/repeatable-installs/> (docs, checked 2026-10-20)

### NO-OBSOLETE-BACKPORTS

No backport of what the standard library has had for years.

`typing`, `enum34`, `futures`, `pathlib` or `dataclasses` from PyPI shadow the standard library and break installs.

- Applies to: python (language)
- Found: by a script
- Closed: `ion repo fix --rule NO-OBSOLETE-BACKPORTS`
- Source: <https://pypi.org/project/typing/> (docs, checked 2026-10-20)

### PINNED-ACTIONS

GitHub Actions and reusable workflows pinned to a full commit SHA.

A tag can be moved to other code at any time; a full commit SHA cannot.

- Applies to: github-actions (tool)
- Found: by a script
- Closed: `ion repo fix --rule PINNED-ACTIONS`
- Source: <https://docs.github.com/en/actions/reference/security/secure-use> (docs, checked 2026-10-19)

### SUPPORTED-RUNTIMES

Python and Node versions still supported upstream.

A runtime past its end of life gets no more security fixes.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule SUPPORTED-RUNTIMES`
- Source: <https://devguide.python.org/versions/> (docs, checked 2026-10-20)
- Source: <https://nodejs.org/en/about/previous-releases> (docs, checked 2026-10-20)
- Source: <https://endoflife.date/python> (adoption, checked 2026-10-20)

### UPDATE-COOLDOWN

New dependency versions wait a few days before they are proposed.

A brand-new release is not proposed at once: a broken or compromised one has days to be withdrawn first.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule UPDATE-COOLDOWN`
- Would change: Renovate's minimumReleaseAge and Dependabot's cooldown are both read; uv's exclude-newer counts once it can be relative.
- Source: <https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference> (docs, checked 2026-10-19)

### VULNERABILITY-AUDIT

Dependencies audited for known vulnerabilities in CI.

A vulnerability published today is caught at the next commit, not at the next incident.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule VULNERABILITY-AUDIT`
- Source: <https://github.com/pypa/pip-audit> (docs, checked 2026-10-20)
- Source: <https://docs.npmjs.com/cli/v11/commands/npm-audit> (docs, checked 2026-10-20)
- Source: <https://github.com/ossf/scorecard/blob/main/docs/checks.md> (advisory, checked 2026-10-20)

## On trial, shown but not scored

### UNUSED-DEPENDENCIES

No unused dependency: each one declared is imported somewhere.

An unused dependency is still installed, updated, audited and trusted, for nothing.

- Applies to: every repo
- Found: by a script that flags places, each one confirmed by a reader
- Closed: `ion repo fix --rule UNUSED-DEPENDENCIES`
- Source: <https://deptry.com/rules-violations/#unused-dependencies-dep002> (docs, checked 2026-10-21)
- Source: <https://knip.dev/typescript/unused-dependencies> (docs, checked 2026-10-21)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `NEW-DEPENDENCY` | A new dependency is justified: maintained, needed, light | every repo |
| `SBOM` | Each deployed image comes with its software bill of materials | containers (tool) |
