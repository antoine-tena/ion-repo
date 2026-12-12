# A pull request that reads in five minutes

The model for every PR body ion-repo writes (`/repo:upstream-pr`, `/repo:report`): a reader who
has never seen the ticket, the fork or the conversation understands why, reviews in order, tests,
and knows what changes for them. Copy the shape, not the words. Written in the maintainer's
language; in French the sections are Résumé, Comment relire, Comment tester, Impact.

## The example

> **Title:** `fix(auth): stop putting the session token in links`
>
> ## Summary
>
> When the main site opens the dashboard app, the session token travels in the URL
> (`?token=…`). It ends up in the browser history, in the web server and proxy logs, and in the
> `Referer` header: anyone who reads one of those logs can sign in as that user.
>
> The token now travels in an `HttpOnly`, `SameSite=Strict` cookie (`Secure` over HTTPS), set
> at sign-in and cleared at sign-out by the main site and read by the dashboard. Links no
> longer carry it.
>
> ## How to review
>
> 1. `site/auth.php`: the cookie is set and cleared.
> 2. `site/views/dashboard.php`: the links without the token.
> 3. `dashboard/auth.py`, then `dashboard/main.py`: the cookie read, the access log writing the
>    path only.
> 4. The two test files.
>
> ## How to test
>
> - `pytest tests/test_token_links.py` → 4 tests pass.
> - `cd dashboard && pytest tests/test_token_cookie.py` → 7 tests pass.
> - By hand:
>   - Sign in and open the dashboard: no token in the URL or the sidebar links.
>   - Signed out, open `…/dashboard/?token=abc`: the sign-in link shows, and `abc` is in no
>     log.
>
> ## Impact
>
> - A saved `?token=` link no longer opens a session: sign in through the main site.
> - No migration, no new environment variable.
> - The cookie has no `Domain` attribute: sites on subdomains never receive it. The dashboard,
>   on the same host, does.

## Why it works

- **Title**: `type(scope): summary`, imperative, says the effect, not the mechanism; readable in
  a list of fifty PRs.
- **Summary, why first**: the problem as the reader would meet it (where the token leaks, what
  an attacker does with it) before a word on the fix. Then the change in two sentences, at the
  level of behaviour, not files.
- **How to review**: an order, the entry point first, tests last; one line per stop, saying what
  to look at there. Mechanical parts (renames, generated files) are named as such so the eye
  skips them.
- **How to test**: each command with its expected result (`→ 4 tests pass`), then the manual
  path a reviewer can follow in a browser, including the case that must fail.
- **Impact**: what changes for those who use it, the breaking part first; "no migration, no new
  variable" is said, since a reviewer would ask. A design limit a reviewer would wonder about
  (here, subdomains) goes here, in one line.
- **Left out**: the ticket ID, how the work was organised, the fork's paths, a file-by-file list
  of changes, a rollback section (`git revert` is known), anything that does not help this
  reader decide.
