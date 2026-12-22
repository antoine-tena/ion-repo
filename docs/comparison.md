# ion-repo compared

[Docs](README.md) · before: [Versions and releases](releases.md)

What each neighbouring tool does, from its own documentation, read on 22 December 2026. Several of
them work well beside ion-repo, and it relies on some: [Copier](https://copier.readthedocs.io)
renders its template, Dependabot or Renovate raises the versions.

| Tool | What it brings | What it works on |
|---|---|---|
| Dependabot, Renovate | pull requests that raise dependency versions | many ecosystems |
| Copier, cruft | template changes merged into the projects made from it | any language, with your template |
| sp-repo-review | a list of checks, passed or failed | scientific Python packages |
| OpenRewrite | recipes that rewrite source code | Java first, other languages growing |
| AWS Transform | analyses and pull requests across an organisation's repos, by AI agents | many languages, in an AWS account |
| Claude Code's `/doctor` | a checkup of your Claude Code setup | Claude Code |
| ion-repo | a score, scripted fixes, a template and rules kept current | Django and Nuxt first |

A wrong or outdated line here is a bug: [open an
issue](https://github.com/antoine-tena/ion-repo/issues).

## Dependabot and Renovate

Dependabot [raises pull requests](https://docs.github.com/en/code-security/dependabot/dependabot-version-updates/about-dependabot-version-updates)
that update dependencies, for security or to stay current, and
[waits 3 days by default](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference#cooldown-)
before proposing a new version, security updates aside. Renovate does it on
[GitHub, GitLab, Bitbucket, Azure DevOps and others](https://github.com/renovatebot/renovate#platforms),
can [wait a set time too](https://docs.renovatebot.com/key-concepts/minimum-release-age/), and can
even [update a Copier template](https://docs.renovatebot.com/modules/manager/copier/).

Keep them. ion-repo does not replace either: the standard has a rule that asks for one of them, and
`ion repo fix` sets Dependabot up. ion-repo looks at what is around the versions: whether the CI
runs the tests, whether images run as root, whether a secret is committed.

## Copier and cruft

Copier [creates a project from a template and updates it](https://copier.readthedocs.io/en/stable/updating/)
when the template changes, conflicts marked in the files. Cruft
[does the same for Cookiecutter templates](https://github.com/cruft/cruft#readme), and `cruft check`
tells a CI whether a project is up to date with its template.

Both take any template, in any language: choose them when you write your own. ion-repo is one
Copier template, with its opinions, and what surrounds it: dependencies upgraded and checks run in
the same command, old names converted, and the standard measured on repos that never came from a
template.

## sp-repo-review

[sp-repo-review](https://github.com/scientific-python/cookie#readme) checks a repo against the
[Scientific Python Development Guide](https://learn.scientific-python.org/development/), which
explains each practice. It runs [in the browser on any public GitHub
repo](https://learn.scientific-python.org/development/guides/repo-review/), or on your machine. The
framework under it, [repo-review](https://github.com/scientific-python/repo-review#readme), takes
checks written by others as plugins.

For a scientific Python package, it knows your field better than ion-repo. The idea is the closest
to `ion repo score`. ion-repo adds the fixes by script, each proven by the repo's checks, and rules
for Django, Vue, containers and GitHub Actions.

## OpenRewrite

[OpenRewrite](https://docs.openrewrite.org/) rewrites source code with recipes: framework
migrations, security fixes, style. It began with Java and is widening its languages. Its core is
[under the Apache license](https://docs.openrewrite.org/licensing/openrewrite-licensing), newer
language modules and part of the recipes under Moderne's own licenses. Moderne sells a platform
that runs them over many repos.

To move a Java codebase to the next Spring Boot, use OpenRewrite: ion-repo has nothing like it.
ion-repo's scripts mostly change what surrounds the code: CI, images, lockfiles, settings of
tools.

## AWS Transform

[Continuous modernization](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html),
[generally available since August 2026](https://aws.amazon.com/about-aws/whats-new/2026/7/aws-transform-continuous-general-available),
analyses every connected repo on a schedule, groups what it finds and opens pull requests you
review. AWS says it is built for central platform teams that keep many repositories current. It
runs in your AWS account, and the work of its agents is
[billed by the minute](https://aws.amazon.com/transform/pricing/).

It goes further into the code, and across an organisation. `ion repo score` and `ion repo fix` are
scripts: they run on your machine, cost nothing and use no model.

## Claude Code's `/doctor`

[`/doctor`](https://code.claude.com/docs/en/skills#check-your-setup-with-/doctor) checks your
Claude Code setup: the installation, unused skills and MCP servers, `CLAUDE.md` files that are too
long, permissions. It proposes fixes and applies them once you confirm.

It looks at Claude Code, ion-repo at the repo. Run both. ion-repo also has a doctor, `ion repo
doctor`, for the tools a repo needs on your machine.

## Tools that measure a repo

Beside `ion repo score`, other tools look at the same repository from other angles. None replaces
the others.

| Tool | What it is for | Overlap with ion repo score | Fixes | How it runs |
|---|---|---|---|---|
| **ion repo score** | Practices of the repo: supply chain, CI, containers, tests, typing, Django and Vue security | | `ion repo fix`, a commit per rule, checks run before and after; `--roadmap` for Claude Code | Local command, no account |
| [**OpenSSF Scorecard**](https://github.com/ossf/scorecard) | Supply-chain posture of a GitHub or GitLab project | Pinned actions, token permissions, dependency updates | Remediation advice, no automated fix | Command or GitHub Action, with a token |
| [**SonarQube**](https://docs.sonarsource.com/sonarqube-server/2026.6/analyzing-source-code/languages/overview) | Bugs, security and maintainability inside the code, across dozens of languages | Analyzes Dockerfiles, and GitHub Actions workflows in its commercial editions | Suggestions in the editor | Server or cloud |
| [**Codacy**](https://docs.codacy.com/getting-started/supported-languages-and-tools/) | Many linters gathered in one hosted service | Dockerfiles (Hadolint), GitHub Actions workflows, dependency scans (Trivy) | See its documentation | Hosted service |
| [**DeepSource**](https://docs.deepsource.com/docs/analyzers) | Static analysis of the code, language by language | Analyzes Dockerfiles | See its documentation | Hosted service |
| [**Snyk**](https://docs.snyk.io/scan-with-snyk/snyk-container/scan-your-dockerfile) | Known vulnerabilities in dependencies, images and code | Analyzes Dockerfiles and their base images | See its documentation | Command or hosted service, with an account |
| [**repolinter**](https://github.com/todogroup/repolinter) | Files an open-source project should have; archived since February 2026 | README, license | Fixes declared by its rules | Local command |
| [**CHAOSS metrics**](https://chaoss.community/kb-metrics-and-metrics-models/) | Health of the community around a project | None | None: definitions of metrics | Other tools compute them |

When another one is the better choice:

- **Snyk** knows which dependency has a known vulnerability. ion-repo only checks that an audit
  runs in the CI.
- **SonarQube, Codacy and DeepSource** read the code line by line, in far more languages.
  ion-repo checks that linters and strict type checkers are set up and run, and leaves the lines to
  them.
- **OpenSSF Scorecard** covers any project on GitHub or GitLab, whatever its language, and its public
  score is widely recognized. ion-repo runs it on itself.
- **CHAOSS** says whether the people around a project are enough, which no file can tell.

What ion-repo adds:

1. **One list for the whole repo.** The CI, the containers, the tests, the typing and the framework's
   security settings in the same score, each rule with its reason, its sources and the date they
   were checked.
2. **Fixes tried on your own checks.** `ion repo fix` works on a branch, one commit per rule, without
   an API key; a fix that breaks your lint, types or tests is set aside with its log.
3. **The rest handed to Claude Code.** What needs judgment (writing tests, splitting code) goes to
   `ion repo score --roadmap`, files and lines included, and `/repo:modernize` works through it, a
   commit per rule.

Its limits: rules written for Python and JavaScript stacks first, no analysis of vulnerabilities, no
view of the code's logic.

## When ion-repo is the wrong choice

- You want your own template, in your own stack: Copier.
- Your code is Java, Go, Rust, PHP or .NET: the score covers only the rules that hold everywhere.
- You need a tool with a company behind it: one maintainer writes ion-repo, in `0.x`.
- You want no opinion on your tools: ion-repo chooses uv, pnpm and podman.
