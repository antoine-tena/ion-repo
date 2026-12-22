# What `ion repo dev` detects, measured on public repos

Measured on 2026-12-22 (ion-repo#T-351): 34 public repos, what `ion repo dev` would start in each
against what their README says to run.

| | Before | After |
| --- | --- | --- |
| Detected as the README says | 19 of 31 (61%) | 29 of 31 (94%) |
| … and no question asked in a terminal | 18 of 31 (58%) | 27 of 31 (87%) |

Three more repos say nothing about running them locally and are left out of the 31.

These figures say which **commands** are chosen, not that a server comes up: nothing was installed
or run (equivalence between two commands is judged by reading them), and most of these apps also
need a database, an `.env` or a setup step first.

"After" is measured on the very repos the fixes were written from. It shows the misses are fixed,
not what `ion repo dev` would score on repos it has never seen, which would be lower.

## Method

- The list was fixed and committed before any clone or run, chosen for variety: monorepos,
  Procfiles, compose files, Makefiles, Justfiles, devcontainers, nine languages.
- Shallow clones. Nothing of them was executed, installed or imported: `dev_processes` only reads
  files. Their READMEs were read as data.
- The reference is what the README says a developer runs locally, or the development document of
  the repo it links to.
- A repo counts when every web, API and front server documented would be started, by the same
  program or its equivalent (`fastapi dev` and `uvicorn app.main:app`, `npm start` and the script
  it names), and nothing that starts a server twice, an undocumented one or a production binary.
  Background workers and databases are not required.
- Where only a compose file is documented, starting the compose stack counts.
- A question in a terminal: the menu of what to run (from three processes on, Enter taking
  everything), or compose against scripts. Outside a terminal nothing is ever asked.

## Repos

"Before" is ion-repo at `6b11ba9a`.

| Repo (revision) | The README says | Before | After |
| --- | --- | --- | --- |
| `fastapi/full-stack-fastapi-template` (7578e890e3) | `fastapi dev`, `bun run dev` | miss: front started twice, once by pnpm | yes |
| `miguelgrinberg/microblog` (a975ef6486) | nothing | left out | left out |
| `healthchecks/healthchecks` (54c16e9243) | `manage.py runserver` | yes | yes |
| `saleor/saleor` (30e96205b5) | `poe start` | miss: `runserver` | yes |
| `wsvincent/djangox` (063b54bd74) | `manage.py runserver` | yes | yes |
| `flaskbb/flaskbb` (e518ebc365) | `make run` | yes | yes |
| `simonw/datasette` (1b5acfa5a9) | `datasette serve` a database | miss: nothing (`@serve`) | yes (`just serve`) |
| `streamlit/demo-self-driving` (10583da39d) | `streamlit run streamlit_app.py` | miss: nothing | yes |
| `github/codespaces-flask` (579b02286e) | `flask --debug run` | yes | yes |
| `heroku/python-getting-started` (e6575ed49c) | nothing local (deploy only) | left out | left out |
| `sahat/hackathon-starter` (45829bbb98) | `npm start` | yes | yes |
| `gothinkster/node-express-realworld-example-app` (30b68e1e88) | `nx serve api` | yes | yes |
| `heroku/node-js-getting-started` (8225dc9aa2) | `npm start` | yes | yes |
| `vercel/commerce` (f7521d57d2) | `pnpm dev` | yes | yes |
| `t3-oss/create-t3-turbo` (8f945b7bb3) | `pnpm dev` | miss: web app started twice | yes |
| `excalidraw/excalidraw` (9743fa54f9) | `pnpm start` | yes, asks compose or scripts | yes, asks compose or scripts |
| `documenso/documenso` (1af8027891) | `npm run dev` | miss: same app twice, two more apps | yes |
| `denoland/saaskit` (bc8043e85a) | `deno task start` | yes | yes |
| `gothinkster/golang-gin-realworld-example-app` (de2be2ab88) | `go run hello.go` | miss: nothing | yes (`go run .`) |
| `miniflux/v2` (5cf94caac3) | `make run` | miss: production binary of the `Procfile` | yes |
| `go-gitea/gitea` (a93ab78452) | `make watch` | yes | yes |
| `bxcodec/go-clean-arch` (e06c6d0cb3) | `make up` (compose) | yes | yes |
| `launchbadge/realworld-axum-sqlx` (f1b2565477) | `cargo run` | yes | yes |
| `LukeMathWalker/zero-to-production` (970987c5f7) | `cargo run` | yes | yes |
| `rust-lang/crates.io` (7d1f9a983e) | `cargo run -- server`, `pnpm dev:local` in `svelte/` | miss: release binaries of the `Procfile` | **miss**: unchanged |
| `lobsters/lobsters` (3ba51d2ba1) | `rails server` | yes | yes |
| `mastodon/mastodon` (4a72959c32) | `bin/dev` | miss: crash on the workspace `.` | yes, asks what to run |
| `laravel/laravel` (238e7861b1) | nothing | left out | left out |
| `BookStackApp/BookStack` (173fd868bc) | `docker compose up` | miss: asset watchers only | **miss**: PHP server and assets on the machine, asks compose or scripts |
| `spring-projects/spring-petclinic` (3be767b4d6) | `./mvnw spring-boot:run` or `./gradlew bootRun` | yes | yes |
| `plausible/analytics` (e25e7c3f06) | `make server` | yes | yes |
| `livebook-dev/livebook` (932cf1d97e) | `mix phx.server` | yes | yes |
| `dockersamples/example-voting-app` (63e9150ca1) | `docker compose up` | yes | yes |
| `dotnet/eShop` (f75cb1d7f5) | `aspire run` | miss: nothing | yes |

## Fixed

Each with a made-up tree in `tests/test_dev_corpus.py`: a workspace pattern `.` (crash); a Go
program whose `main` is not in `main.go`; `streamlit_app.py`; a quiet `@recipe` of a Justfile; a
Makefile or Justfile target beside a production `Procfile`; a `Procfile` beside a `Procfile.dev`;
variants of a `dev` script; a root script that only runs a folder with its own server; a
`Procfile.dev` line running a script; a workspace member's package manager, taken from the root's
lock; a poe task; Laravel's PHP server; .NET Aspire.

## Still missed

- `rust-lang/crates.io`: its `Procfile` names release binaries, and the server needs a subcommand
  (`cargo run -- server`) no file declares as a dev command.
- `BookStackApp/BookStack`: it documents compose only, for an app that also runs on the machine:
  `ion repo dev` asks which of the two in a terminal, and runs the machine outside one.
- Seen but not counted, its README saying nothing: `miguelgrinberg/microblog` still runs the
  `gunicorn` of its `Procfile`, where `flask run` would reload.
- Not in the corpus and not detected: an ASP.NET project without Aspire.
