# ion-repo#T-466 · Server backup: copy the project's R2 buckets off-site too
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/t466-server-backup-copy-project-r2, since 2026-12-08
- **Opened**: 2026-12-08
- **Effort**: M · **Owner**: @antoine-tena · **Due**: —
- **Session**: claude sonnet medium
- **Touches**: template `config/vps/backup.sh`, `restore-test.sh`, `docs/operations/production.md`; migration no; API contract no
- **Origin**: emberstudio#T-56, 8 December 2026: the studio's files (client photos of the editor,
  study space media) live only in R2 buckets, and the generated `backup.sh` copies the database alone

The generated `backup.sh` dumps PostgreSQL and, when `/root/.restic-env` exists, sends the dump to
restic. A project whose files live in an R2 bucket (`DJANGO_MEDIA_BUCKET`, `DJANGO_SITES_BUCKET`)
has no copy of them anywhere: R2 keeps no versions, a deleted or overwritten object is lost.

- [ ] `backup.sh daily`: for each bucket the project lists (one setting, e.g. `BACKUP_BUCKETS` in
  `/root/.restic-env`, with the bucket's read key), mirror it into a folder under `/root/backups`
  (`rclone sync`, or `restic backup` of a mounted copy), then restic backs it up with the dump,
  tagged per bucket. Unchanged objects cost nothing ([backup cap 8 GB], `ion host backup check`).
- [ ] Read key only: the mirror never writes to the source bucket.
- [ ] restic run by systemd has no `HOME`: it warns `unable to open cache` and rereads the whole
  repository at each run. Set `RESTIC_CACHE_DIR=/root/.cache/restic` (or `Environment=HOME=/root`
  in the unit).
- [ ] `restore-test.sh`: restores the latest bucket snapshot into a throwaway folder and counts its
  objects against the bucket; a gap fails the test.
- [ ] `production.md`: how to restore one object and a whole bucket.
- [ ] Test on a generated Django project with a MinIO bucket in podman: backup, delete an object,
  restore it.

Done when a deleted object of a project's bucket comes back from the off-site copy.
