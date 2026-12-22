# How ion repo score compares

`ion repo score` measures engineering practices against a sourced standard (`ion repo standard`),
then fixes what a script can fix and hands the rest to Claude Code. Other tools look at the same
repository from other angles. None replaces the others.

Checked against each tool's own documentation on 22 December 2026; these products move fast, so
follow the links before choosing.

## Side by side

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

## When another tool is the better choice

- **Snyk** knows which dependency has a known vulnerability. ion-repo only checks that an audit
  runs in the CI.
- **SonarQube, Codacy and DeepSource** read the code line by line, in far more languages.
  ion-repo checks that linters and strict type checkers are set up and run, and leaves the lines to
  them.
- **OpenSSF Scorecard** covers any project on GitHub or GitLab, whatever its language, and its public
  score is widely recognized. ion-repo runs it on itself.
- **CHAOSS** says whether the people around a project are enough, which no file can tell.

## What ion-repo adds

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
