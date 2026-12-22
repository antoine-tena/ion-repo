# ion-repo#T-351 · `ion repo dev` runs any repo without being told
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: done on feat/t351-dev-corpus, awaiting merge (2026-12-22)
- **Opened**: 2026-10-26
- **Effort**: L · **Owner**: — · **Due**: —
- **Origin**: antoine's answers of 26 October 2026 (Q111: "incredible, but its detection must widen
  so it launches everything without being told"), decision 40

The repos of `ion repo adopt` (decision 4) are laid out every way: monorepos, Procfiles, compose
files, `package.json` scripts, Makefiles, Justfiles, devcontainers.
- [x] Detection from existing work first (doctrine 14): the files Railpack's and Nixpacks' providers
  read, rewritten in `dev/providers.py` for local servers; Procfiles, Justfiles, Makefiles,
  devcontainers, monorepo folders, compose-only repos (feat/t351-dev-auto-detect, 2026-12-22).
- [x] Measured on a corpus of public repos: the share of repos whose servers come up with no
  question; each miss a test. Done as detection, not as servers coming up (nothing cloned was run):
  34 repos, detected as the README says 19 of 31 before, 29 of 31 after (18 and 27 with no question
  in a terminal), measured on the repos the fixes were written from. Method, table and the two
  misses left without a fix in `docs/dev-detection.md`; tests in `tests/test_dev_corpus.py`.

Corpus of the last box, fixed on 2026-12-22 before any clone or run: `fastapi/full-stack-fastapi-template`, `miguelgrinberg/microblog`, `healthchecks/healthchecks`, `saleor/saleor`, `wsvincent/djangox`, `flaskbb/flaskbb`, `simonw/datasette`, `streamlit/demo-self-driving`, `github/codespaces-flask`, `heroku/python-getting-started`, `sahat/hackathon-starter`, `gothinkster/node-express-realworld-example-app`, `heroku/node-js-getting-started`, `vercel/commerce`, `t3-oss/create-t3-turbo`, `excalidraw/excalidraw`, `documenso/documenso`, `denoland/saaskit`, `gothinkster/golang-gin-realworld-example-app`, `miniflux/v2`, `go-gitea/gitea`, `bxcodec/go-clean-arch`, `launchbadge/realworld-axum-sqlx`, `LukeMathWalker/zero-to-production`, `rust-lang/crates.io`, `lobsters/lobsters`, `mastodon/mastodon`, `laravel/laravel`, `BookStackApp/BookStack`, `spring-projects/spring-petclinic`, `plausible/analytics`, `livebook-dev/livebook`, `dockersamples/example-voting-app`, `dotnet/eShop`.
