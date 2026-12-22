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

## When ion-repo is the wrong choice

- You want your own template, in your own stack: Copier.
- Your code is Java, Go, Rust, PHP or .NET: the score covers only the rules that hold everywhere.
- You need a tool with a company behind it: one maintainer writes ion-repo, in `0.x`.
- You want no opinion on your tools: ion-repo chooses uv, pnpm and podman.
