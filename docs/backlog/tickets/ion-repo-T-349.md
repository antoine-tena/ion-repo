# ion-repo#T-349 · A daily digest mail: issues, pull requests, discussions, gap reports
- **Type**: idea
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-26
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: antoine's answers of 26 October 2026 (Q45: "a recap mail would be great; even better,
  a free agent that only receives PRs and issues and mails me an ultra simple recap"), decision 19

- [x] A scheduled workflow of ion-repo's repo (free on a public repo), once a day: what opened, what
  waits for antoine, the gap reports (ion-repo#T-38), each in one line with its link; nothing sent on an
  empty day.
- [x] Written by script first (no tokens); a model's summary only if the script's is not clear
  enough, through a free tier (GitHub Models).
- [ ] The mail account through `/repo:token` (`.mail/`), the address antoine gives.

Left (22 December 2026): the third box only, antoine's: a mail account and the `MAIL_*` Actions secrets
(`docs/backlog/urgent.md`), then a run by hand (`dry_run` off) to see the mail arrive. The workflow is
in place and skips every step until `MAIL_HOST` exists.
