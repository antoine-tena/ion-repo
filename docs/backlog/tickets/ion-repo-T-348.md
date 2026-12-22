# ion-repo#T-348 · Opt-in telemetry: which commands run, and how they end
- **Type**: idea
- **Priority**: 🟡 normal
- **Status**: blocked — the code is in (2026-12-22) and silent: no question, nothing sent, until the PostHog EU project exists
- **Opened**: 2026-10-26
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: antoine's answers of 26 October 2026 (Q96: "yes, we need telemetry!"), reversing
  S05; decision 19

Which commands strangers run, and where they fail, decides what to merge or drop (ion-repo#T-10). Go chose
opt-in after its 2023 debate, and HN's readers judge a launch on it: opt-in it is.
- [x] Asked once, at install or at the first command, answer "no" by default; `ion repo set
  telemetry=on|off`; `ION_REPO_NO_TELEMETRY=1` and CI (`CI=true`) never send.
- [x] Sent: ion-repo's version, the command, its outcome and duration, the OS family, the stack; never
  a path, a repo name, a file's content, an identity. A page of the reference lists every field.
- [ ] An existing service with an EU region and a free tier (to choose with sources), no server
  of ion-repo's (decision 20).
- [ ] PostHog Cloud EU chosen (`docs/telemetry.md`). Left, by antoine: create the project
  (https://eu.posthog.com/signup), turn its IP capture off (Settings, Project, General), then
  give its write-only key for `DEFAULT_API_KEY` in `src/ion_repo/telemetry.py`; the page's first
  paragraph and `test_nothing_is_asked_while_there_is_no_project_to_send_to` change with it.
