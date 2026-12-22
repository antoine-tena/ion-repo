# ion-repo#T-351 · `ion repo dev` runs any repo without being told
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: in progress — branch feat/t351-dev-corpus, since 2026-12-22
- **Opened**: 2026-10-26
- **Effort**: L · **Owner**: — · **Due**: —
- **Origin**: antoine's answers of 26 October 2026 (Q111: "incredible, but its detection must widen
  so it launches everything without being told"), decision 40

The repos of `ion repo adopt` (decision 4) are laid out every way: monorepos, Procfiles, compose
files, `package.json` scripts, Makefiles, Justfiles, devcontainers.
- [x] Detection from existing work first (doctrine 14): the files Railpack's and Nixpacks' providers
  read, rewritten in `dev/providers.py` for local servers; Procfiles, Justfiles, Makefiles,
  devcontainers, monorepo folders, compose-only repos (feat/t351-dev-auto-detect, 2026-12-22).
- [ ] Measured on a corpus of public repos: the share of repos whose servers come up with no question;
  each miss a test. Only synthetic repos so far (`tests/test_dev_providers.py`): clone some thirty
  public repos in `~/.cache`, compare `dev_processes` to what each README says to run.

Corpus of the last box, fixed on 2026-12-22 before any clone or run: `fastapi/full-stack-fastapi-template`, `miguelgrinberg/microblog`, `healthchecks/healthchecks`, `saleor/saleor`, `wsvincent/djangox`, `flaskbb/flaskbb`, `simonw/datasette`, `streamlit/demo-self-driving`, `github/codespaces-flask`, `heroku/python-getting-started`, `sahat/hackathon-starter`, `gothinkster/node-express-realworld-example-app`, `heroku/node-js-getting-started`, `vercel/commerce`, `t3-oss/create-t3-turbo`, `excalidraw/excalidraw`, `documenso/documenso`, `denoland/saaskit`, `gothinkster/golang-gin-realworld-example-app`, `miniflux/v2`, `go-gitea/gitea`, `bxcodec/go-clean-arch`, `launchbadge/realworld-axum-sqlx`, `LukeMathWalker/zero-to-production`, `rust-lang/crates.io`, `lobsters/lobsters`, `mastodon/mastodon`, `laravel/laravel`, `BookStackApp/BookStack`, `spring-projects/spring-petclinic`, `plausible/analytics`, `livebook-dev/livebook`, `dockersamples/example-voting-app`, `dotnet/eShop`.
