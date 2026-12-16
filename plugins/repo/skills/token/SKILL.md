---
name: token
description: Set up a service's credentials (PyPI, Stripe, an API, a host…): the token in Bitwarden if the machine has `secrets`, else `.<service>/token` (chmod 600), its scope in `.<service>/config`, one command pasting it unseen. Use when a task needs an API key or token, or the user wants to give one.
argument-hint: "<service> [what the token is for]"
---

Service: the first word of `$ARGUMENTS` (lowercase, e.g. `pypi`); the rest says what the token
is for. The user always pastes the secret themselves: never ask them to type it in the
conversation, never read it back, never print it, never commit it.

1. At the repo root (`git rev-parse --show-toplevel` of the main tree, not of a worktree), create
   `.<service>/` and add `.<service>/` to `.git/info/exclude` if it is not there; check with
   `git check-ignore -q .<service>/config`.
2. Write `.<service>/config`: `key=value` lines, with comments that say what the token is for,
   the scope to choose when creating it (as narrow as possible) and where it is used (a GitHub
   secret, an env variable…) and how to read it (`# Secrets : secrets get <repo>/.<service>/token`
   when the machine has `secrets`). Keep an existing `config`: complete it, don't overwrite it.
3. Give the direct link of the page that creates the token (e.g.
   https://pypi.org/manage/account/token/), the account to be signed in to when the service has
   several, the scope to pick, then this command, to run in their own terminal (not with Claude
   Code's `!`: stdin must be a terminal):

       ion repo token <service>

   It asks hidden, shows a mask and length once pasted, refuses an empty paste or a command,
   writes `.<service>/token` (chmod 600), and adds `.<service>/` to `.git/info/exclude`.
   When the machine has the `secrets` command (`command -v secrets`), append
   `&& cd <root> && secrets push .<service>/token && rm .<service>/token`: Bitwarden keeps the
   only copy.
   Use `--to "<command>"` to pipe the secret directly into another tool (`wrangler secret put NAME`,
   `gh secret set NAME`) without writing to disk, or `--generate [LENGTH]` to generate a secret on
   the machine, save it in `.<service>/token`, and optionally push it with `--to` without showing
   it to Claude.
   For a two-part credential (key and secret), give **one command per block**, and tell the user
   to run it alone and say "done" before giving the next one — pasting two at once feeds the
   second command as the first one's secret.
4. When they say it is done: check that it exists without displaying it - in Bitwarden
   (`secrets list` names it), else the file is not empty and is `600` (`stat -c %a`). Check
   without printing it that the value does not start like a shell command (`read `, `cd `,
   `printf `, `secrets `, `export `): if it does, report a wrong paste without printing the value
   and repeat step 3. Try the key at once with a harmless read against the service before moving on.
   Then use it only inside the command that needs it: `$(secrets get <repo>/.<service>/token)`,
   else `$(cat <root>/.<service>/token)`; `gh secret set <NAME>` reads either on its standard
   input.
