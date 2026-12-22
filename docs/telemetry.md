# Telemetry

ion-repo counts commands **only if you say yes**. Today it neither asks nor sends anything, whatever
the setting: the project that would receive the counts does not exist yet. This page says how it
will work.

## How it works

- Asked once, at `ion repo install` or at your first command in a terminal. Enter, or anything but a
  yes, means no.
- `ion repo set --global telemetry=off` (or `on`) changes it at any time; it is kept in
  `~/.config/ion-repo/config.toml`.
- `ION_REPO_NO_TELEMETRY=1` and `CI=true`: never asked, never sent.
- One request at the end of a command, given up after about a second and silent when it fails.

## What is sent

A JSON request to PostHog Cloud EU (`https://eu.i.posthog.com/capture/`), the event
`ion_repo_command`:

| Field | Example | Notes |
|---|---|---|
| `distinct_id` | `c8f2…` | Drawn at random for each command: two commands cannot be linked |
| `version` | `0.4.17` | ion-repo's version |
| `command` | `check` | Its name only, never its arguments or options |
| `outcome` | `ok` | `ok`, `error` or `interrupted` |
| `duration_ms` | `412` | How long it took |
| `os` | `linux` | `linux`, `wsl`, `macos` or `windows` |
| `stack` | `django+nuxt` | Backend and frontend of the repo, or `none` |
| `$geoip_disable` | `true` | Asks PostHog not to work out a location |

Never sent: a path, a repo's name, an address of a remote, a file's content, a command's arguments,
the names of the machine or of the person.

**Your IP address.** PostHog receives it, as any server you call does. The project will be set to
discard it before ion-repo asks its first question.

## Why PostHog

- Hosted in the European Union, with a setting to discard IP addresses
  ([data collection](https://posthog.com/docs/privacy/data-collection)).
- A free tier ([pricing](https://posthog.com/pricing)), and no server for ion-repo to run.
- A plain HTTPS request: no library added to ion-repo.
