<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# The Ion standard

[Docs](../README.md) · [Score](../score.md) · [Fix](../fix.md) · [Modernize](../modernize.md)

The practices ion-repo stands behind, one small file per rule, each with its reason, its
sources and the date they were last checked. `ion repo score` measures a repo against
them: 43 rules are scored, and a script closes 20 of those.

Levels are those of the [Thoughtworks Technology Radar](https://www.thoughtworks.com/radar/faq):

- `adopt` (43): scored, with a source checked in the last six months
- `trial` (4): shown, not scored
- `assess` (96): drafts, shown on request
- `hold` (0): practices dropped

Sources are weighed in this order: official docs, security advisories, measured studies,
adoption data, blogs.

```sh
ion repo standard                    # scored and on trial, by theme
ion repo standard PINNED-ACTIONS     # one rule in full
ion repo standard --scope django     # what applies to Django
ion repo standard --level assess     # the drafts
```

Up to v0.4.17 the command is `ion repo grid`, still accepted since.

A repo that differs on purpose says so with a reason and an end date:
`ion repo waive REPO-MAP --reason "the README covers this small app"`. The rule then
leaves the count until that date ([charter](../charter.md#waivers)).

| Theme | What it speaks of | Scored | Trial | Drafts |
|---|---|---:|---:|---:|
| [Structure](structure.md) | where things live in the repo, and how a reader finds them | 1 | 0 | 1 |
| [Code standards](code-standards.md) | linters, naming, and the habits that hide bugs | 5 | 1 | 13 |
| [Typing and API contracts](api-typing.md) | static types, and the contract between two sides | 5 | 0 | 7 |
| [Architecture](architecture.md) | which part of the code may call which | 0 | 0 | 7 |
| [Data and migrations](data-migrations.md) | the database schema and how it changes | 1 | 1 | 3 |
| [Background tasks](background-tasks.md) | work done outside a request | 0 | 0 | 4 |
| [Concurrency](concurrency.md) | two things happening at the same time | 0 | 0 | 2 |
| [Cache](cache.md) | what is kept, for how long, and what empties it | 0 | 0 | 2 |
| [Errors and logs](errors-logs.md) | what is caught, and what is written down | 0 | 0 | 2 |
| [Application security](app-security.md) | secrets, injections, sessions and permissions | 9 | 1 | 13 |
| [Personal data](personal-data.md) | what is stored about a person, and for how long | 0 | 0 | 1 |
| [Supply chain](supply-chain.md) | dependencies, images and actions written by others | 9 | 1 | 2 |
| [Tests](tests.md) | what proves that a change is safe | 2 | 0 | 8 |
| [Performance](performance.md) | queries, page weight and response times | 0 | 0 | 4 |
| [Front end and accessibility](front-accessibility.md) | pages everyone can use | 0 | 0 | 4 |
| [Containers](containers.md) | images and the way they run | 3 | 0 | 0 |
| [Operations](operations.md) | deployments, backups and restarts | 1 | 0 | 5 |
| [Observability](observability.md) | how you learn that production is unwell | 0 | 0 | 4 |
| [CI and CD](ci-cd.md) | what runs on each change, and with which rights | 5 | 0 | 1 |
| [Git and versions](git-versions.md) | branches, commits and releases | 1 | 0 | 6 |
| [Docs and tracking](docs-tracking.md) | what is written for the next person | 1 | 0 | 1 |
| [AI-assisted work](ai-assisted.md) | coding agents, and features built on a model | 0 | 0 | 4 |
| [Business domain](business-domain.md) | money, bookings and other rules of a trade | 0 | 0 | 2 |

The rules live in [ion-score](https://github.com/antoine-tena/ion-score), the engine
behind `ion repo score`. A rule you find wrong or missing: [open an issue](https://github.com/antoine-tena/ion-repo/issues).
