# ion-repo#T-463 · A VPS project runs its own extra services, kept across `ion repo update`
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/t463-extra-services, since 2026-12-08
- **Opened**: 2026-12-08
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium
- **Touches**: template config/vps (compose, deploy-remote), scripts/ops, docs; tests/test_template.py
- **Release**: v0.4.13
- **Origin**: emberstudio#T-54: the editor's `publisher` and `builder` were added by hand to the generated
  `config/vps/compose.yaml`, which `ion repo update` drops, and `deploy-remote.sh` only switches the main service

The generated stack knows one service (`backend`, else `frontend`) plus `db`. A project that needs more
(a queue worker with its own image, a sandboxed builder) has nowhere to put them that survives an update.
Server know-how goes to ion-host (ion-repo#T-389, ion-host#T-07), but the template still lives here: make
this small and generic, and add a line to ion-host#T-07 so the piece carries it.

- [x] Project-owned `config/vps/compose.extra.yaml` (never generated, optional): its services join the
  stack. `deploy-remote.sh` validates and installs it beside `compose.yaml` and runs podman-compose with
  both files whenever it exists; the rollback restores both.
- [x] Each folder `config/vps/<service>/Containerfile` is an extra image: built at each deployment with the
  build context of the main image, `--build-arg MAIN_IMAGE=<main image>:<sha>`, tagged by sha like the main
  one, retagged `:latest` at the switch, kept and pruned with `KEEP_IMAGES`, brought back by `rollback`.
- [x] After the main service is healthy, extra services are recreated (`up -d --no-deps --force-recreate`).
  One whose `env_file` is missing on the server is not started, and the deployment says so instead of
  failing; `wait_for_healthy_containers` only waits for what was started.
- [x] Relative bind-mount sources of `compose.extra.yaml` missing on the server are created, owned by the
  service's numeric `user:` when it has one.
- [x] Docs: `docs/operations/production.md` (template) says how to add a service; ion-host#T-07 gets a line.

## Files
- `template/{% if deploy == "vps" %}config{% endif %}/vps/deploy-remote.sh.jinja` — edit
- `template/{% if deploy == "vps" %}config{% endif %}/vps/compose.yaml.jinja` — comment pointing to `compose.extra.yaml`
- `template/docs/{% if deploy == "vps" %}operations{% endif %}/production.md.jinja` — edit
- `~/code/Ion/host/ion-host/docs/backlog/backlog.md` — one line in ion-host#T-07 (its own branch and merge)
- `tests/test_template.py` — render with `deploy=vps`; `bash -n` and shellcheck on the script

## Done when
A rendered project with a `compose.extra.yaml` and one `config/vps/<service>/Containerfile` passes
`podman-compose -f compose.yaml -f compose.extra.yaml config`; the script's build, switch, rollback and
prune paths are exercised against a fake `podman` (or a local podman); without the extra files, the
rendered script and compose are unchanged apart from comments.
