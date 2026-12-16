# ion-repo#T-425 · `ion repo dev status|stop` miss the server they started on an Astro site
- **Type**: bug
- **Priority**: 🟡 normal
- **Status**: in progress — branch fix/t425-dev-status-astro, since 2026-12-16
- **Opened**: 2026-11-02
- **Effort**: S · **Owner**: — · **Due**: —
- **Release**: v0.5.1
- **Origin**: `/learn:distill` of the sessions of 2026-11-02, ion-deal session on a copy in `ion-repo-sandbox` (18:24)

On an Astro site made by `ion repo new`, `ion repo dev` started the server (HTTP 200 on 4321), yet
`status` said stopped and `stop` said "nothing was running"; it was killed by hand. Reproduce on a
fresh Astro site in `ion-repo-sandbox`, find why the process is not recorded.
- [x] `status` and `stop` see the Astro server.

Already fixed in develop by 449e55b (2026-12-07, v0.4.17-rc.1): under a coding agent `astro dev`
detached itself and exited. Checked on 2026-12-16 on a fresh Astro site (Astro 7.3.8): the bug
reproduces with `STAY_ATTACHED_ENV` emptied, not on develop. Test:
`tests/test_dev.py::test_astro_is_told_to_stay_the_process_ion_repo_started`.
