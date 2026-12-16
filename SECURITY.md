# Security policy

ion-repo generates CI, deployment scripts and server configuration, so security reports matter.

**Please do not open a public issue for a vulnerability.** Report it privately through
[GitHub's private vulnerability reporting](https://github.com/antoine-tena/ion-repo/security/advisories/new).
You will get an answer within a few days.

Only the latest release (`main`, newest `vN` tag) receives security fixes.

## Verifying a release

ion-repo is a private repository, published nowhere else (no PyPI, no Homebrew since
ion-repo#T-482). Each package of a release is attached to its GitHub Release, built by the
`pypi.yml` workflow from the tagged commit. The packages of releases up to v0.4.11 on PyPI carry a
build provenance attestation (`gh attestation verify <file> --repo antoine-tena/ion-repo`); a
private repository has none.

ion-repo's own workflows, which run in other people's repos, pass [zizmor](https://docs.zizmor.sh)
before every release, and the [OpenSSF Scorecard](https://scorecard.dev/viewer/?uri=github.com/antoine-tena/ion-repo)
grades the repo every week.
