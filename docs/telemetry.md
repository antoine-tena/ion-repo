# Telemetry

ion-repo collects anonymous command counts **only if you explicitly opt in**.

## How opt-in works

- Asked once, at `ion repo install` or the first interactive command, with **"no" (`off`) as the default**.
- Change at any time: `ion repo set telemetry=on` or `ion repo set telemetry=off` (saved in `~/.config/ion-repo/config.toml`).
- `ION_REPO_NO_TELEMETRY=1` and `CI=true` never prompt and never send.
- Sending runs with a short timeout (1 s) and fails silently when offline.

## Fields sent

Every event is sent as a JSON POST to PostHog Cloud EU (`https://eu.i.posthog.com/capture/`) with `event = "ion_repo_command"`:

| Field | Example | Notes |
|---|---|---|
| `distinct_id` | `c8f2…` | Fresh random UUID v4 per event; no cross-command correlation or user identity. |
| `properties.version` | `0.4.17` | Installed `ion-repo` version (without local paths). |
| `properties.command` | `check` | Subcommand name only (never arguments or flags). |
| `properties.outcome` | `ok` | `ok`, `error`, or `interrupted`. |
| `properties.duration_ms` | `412` | Command wall-clock duration in milliseconds. |
| `properties.os` | `linux` | OS family (`linux`, `wsl`, `macos`, or `windows`). |
| `properties.stack` | `django+nuxt` | `<backend>+<frontend>` inside a repo, or `none` outside one. |

**Never sent:** file paths, repository names, git remotes, file contents, command arguments, IP-linked cookies, hostnames, usernames, or any persistent identifier.

## Service choice (with sources)

ion-repo uses **PostHog Cloud EU** (`eu.i.posthog.com`, Frankfurt, Germany), without operating its own server:

- **EU data residency:** PostHog Cloud EU hosts and processes events in Frankfurt, Germany ([PostHog EU Cloud](https://posthog.com/docs/privacy/gdpr-compliance)).
- **Free tier:** 1,000,000 Product Analytics events per month free, resetting monthly ([PostHog Pricing](https://posthog.com/pricing)).
- **Open source & simple HTTP API:** MIT/FOSS core, plain HTTPS JSON `/capture/` endpoint callable with Python's standard library (`urllib.request`), zero SDK dependency added to `ion-repo`.
- **Alternatives considered:**
  - *Aptabase EU*: open-source and EU-hosted, but its free tier caps at 20,000 events/month ([Aptabase Pricing](https://aptabase.com/pricing)).
  - *Axiom*: generous ingest, but its always-free Personal plan restricts edge deployments to the US ([Axiom Limits](https://axiom.co/docs/reference/limits)).
