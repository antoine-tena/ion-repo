# How ion-repo score compares

`ion repo score` measures engineering practices against a sourced grid of 43 adopted rules and
pairs the result with automated fixes and a roadmap for Claude Code. Other tools measure parts of
the same repository from different angles. None replaces the others; each sees things `ion-repo`
does not look at.

## Side by side

| Tool | What it sees | What it misses | Automated fixes | How it runs |
|---|---|---|---|---|
| **ion repo score** | Repo-level practices across supply chain, CI, containers, tests, typing and Django/Vue security | Deep multi-language SAST, runtime CVEs, community health metrics; stacks outside its grid | `ion repo fix` commits rule by rule, proven against your checks; `--roadmap` hands the rest to Claude Code | Local CLI, no token, no account |
| **OpenSSF Scorecard** | Supply-chain posture on GitHub (pinned actions, token permissions, branch protection, dependency updates, security policy) | Code standards, test setup, container hardening, framework security, non-GitHub repos | None (read-only checks) | GitHub Action or CLI, GitHub API token for repo settings |
| **SonarQube** | Deep SAST, bugs, code smells, complexity, duplication and test coverage across ~30 languages | CI supply-chain pinning, Dependabot, container hardening, test shuffling, repo structure | IDE quick fixes and AI suggestions; does not rewrite CI, Docker or project setup | Self-hosted server or SonarCloud, token required |
| **Codacy** | Hosted multi-linter aggregator, complexity, duplication and PR coverage gates | Supply-chain hygiene, container hardening, framework security configuration | PR comments and some auto-fix suggestions | Hosted SaaS, GitHub/GitLab integration |
| **DeepSource** | Static analysis across major languages, bug patterns, anti-patterns and some security checks | CI workflow pinning, container hardening, repo-level rules and dated waivers | Autofix PRs for code-level issues | Hosted SaaS or enterprise server |
| **Snyk** | Dependency CVEs (SCA), container image CVEs, IaC misconfigurations and SAST | Engineering practices (test shuffling, strict typing setup, CI pinning, pre-commit hooks) | Upgrade PRs for known vulnerable dependencies | CLI or SaaS, account and token for full scans |
| **repolinter** | Presence of open-source governance files (README, LICENSE, CONTRIBUTING, CODE_OF_CONDUCT) | Everything about code, tests, CI, containers, dependencies and security | None (report only) | Local CLI |
| **CHAOSS metrics** | Open-source community health (contributor diversity, bus factor, PR/issue response times) | Technical practices, code, CI, containers and security | None (analytics) | GrimoireLab / Augur on repo history |

## What each tool sees better

- **Snyk** maintains a deep vulnerability database for dependencies and container base images. `ion-repo` checks that a dependency audit runs in CI, not the CVEs themselves.
- **SonarQube, Codacy and DeepSource** run deep static analysis inside source files across dozens of languages. `ion-repo` checks that linters and strict type checkers are configured and wired into CI, and leaves per-line code analysis to those tools.
- **OpenSSF Scorecard** scans public GitHub repositories at ecosystem scale and publishes a public score. `ion-repo` aligns with Scorecard's supply-chain checks (and runs Scorecard on itself), then adds language, test and container rules.
- **repolinter** checks open-source project governance files against TODO Group standards.
- **CHAOSS** measures whether a community around a repository is healthy and sustainable, which no static file check can tell.

## What ion-repo adds

1. **Practices between the repo and the code.** Most tools inspect either source lines (SAST) or GitHub metadata. `ion-repo` checks the layer in between: pinned CI actions, read-only workflow tokens, Dependabot cooldowns, non-root read-only containers, shuffled tests, strict typing flags, and Django/Vue security defaults, each rule sourced and dated (`ion repo grid`).
2. **Fixes proven against your own checks.** `ion repo fix` closes mechanical gaps on a branch, one commit per rule, without an API key or token. Every commit runs your repository's own lint, type and test suite before and after; a fix that breaks a check is set aside on its own branch with its log.
3. **A structured handoff to Claude Code.** Gaps that require judgment (adding tests, refactoring, fixing failing migrations) cannot be closed by a script. `ion repo score --roadmap` hands them to Claude Code with exact files and lines, and `/repo:modernize` works through them one commit per rule, each proven closed by `ion repo score --rule`.
