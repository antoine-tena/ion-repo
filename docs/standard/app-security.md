<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Application security

[The Ion standard](README.md) · [Docs](../README.md)

Secrets, injections, sessions and permissions.

In a terminal: `ion repo standard --theme app-security`.

## Scored

### DJANGO-ALLOWED-HOSTS

`ALLOWED_HOSTS` names the hosts, never `*`.

A wildcard lets a forged Host header poison password reset links and caches.

- Applies to: django (framework)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.djangoproject.com/en/stable/ref/settings/#allowed-hosts> (docs, checked 2026-10-20)

### DJANGO-DEBUG-OFF

`DEBUG` is never hard-coded to True in the settings that ship.

Debug pages show settings, code and queries to anyone who triggers an error.

- Applies to: django (framework)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.djangoproject.com/en/stable/howto/deployment/checklist/> (docs, checked 2026-10-20)

### DJANGO-SECRET-KEY

`SECRET_KEY` read from the environment, never written in the settings.

Whoever reads the key can forge sessions and password reset links.

- Applies to: django (framework)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.djangoproject.com/en/stable/howto/deployment/checklist/> (docs, checked 2026-10-20)

### FORGE-SECRET-SCANNING

GitHub scans for secrets and blocks a push that holds one.

A key pushed is a key leaked: push protection stops it before it is public, scanning finds the ones already there.

- Applies to: github (tool)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection> (docs, checked 2026-10-26)

### NO-TRACKED-ENV

No environment file with secrets committed.

A repo should be publishable at any moment without leaking a credential; a committed .env leaks them all.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule NO-TRACKED-ENV`
- Source: <https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html> (advisory, checked 2026-10-19)
- Source: <https://12factor.net/config> (blog, checked 2026-10-19)

### NO-V-HTML

No `v-html` on content that is not sanitized.

`v-html` inserts raw HTML: user content there is cross-site scripting.

- Applies to: vue (framework)
- Found: by a script that flags places, each one confirmed by a reader
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://vuejs.org/guide/best-practices/security.html> (docs, checked 2026-10-20)
- Source: <https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html> (advisory, checked 2026-10-20)

### PRIVATE-VULN-REPORTING

A public repo takes vulnerability reports in private.

Whoever finds a flaw can tell the team without telling the world first.

- Applies to: github (tool)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/configuring-private-vulnerability-reporting-for-a-repository> (docs, checked 2026-10-26)

### SECRET-SCAN

Commits scanned for secrets, before the push or in CI.

A leaked key is cheapest to catch before it is public.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule SECRET-SCAN`
- Source: <https://github.com/gitleaks/gitleaks> (docs, checked 2026-10-20)
- Source: <https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html> (advisory, checked 2026-10-20)

### SQL-PARAMETERS

SQL built with parameters, never by formatting strings.

A value formatted into SQL is an injection waiting for the right input.

- Applies to: python (language)
- Found: by a script that flags places, each one confirmed by a reader
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html> (advisory, checked 2026-10-20)

## On trial, shown but not scored

### CODE-SCANNING

GitHub code scanning is set up.

CodeQL finds whole classes of flaws a linter does not see; it runs on GitHub Actions at each push, a cost ion-repo's CI-at-the-release way weighs first.

- Applies to: github (tool)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.github.com/en/code-security/code-scanning/enabling-code-scanning/configuring-default-setup-for-code-scanning> (docs, checked 2026-10-26)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `CONSTANT-TIME` | Tokens, keys and codes compared in constant time | every repo |
| `CSP-NONCE` | A strict Content-Security-Policy by nonce, no unsafe-inline | every repo |
| `ENCRYPTION` | Very sensitive fields are encrypted at rest | every repo |
| `EXPLICIT-PERMISSIONS` | Every route declares its authentication and permissions | every repo |
| `PUBLIC-ROUTES` | Every public route is listed, rate-limited and tested | every repo |
| `ROW-LEVEL-SECURITY` | Row-level security isolates each user's rows in the database | postgresql (tool) |
| `SECRET-ROTATION` | Secrets can be rotated without a deployment of the code | every repo |
| `SECRETS` | No secret in the code or the repo: the environment carries them | every repo |
| `SECURITY-HEADERS` | HSTS, nosniff, frame and referrer policies on every response | every repo |
| `SESSION-COOKIES` | Session cookies HttpOnly, Secure and SameSite | every repo |
| `SUBRESOURCE-INTEGRITY` | No third-party script loaded without Subresource Integrity | every repo |
| `UPLOADS` | Uploaded files are checked server-side: real type, size, name | every repo |
| `VALIDATE-AT-BOUNDARIES` | Every input from outside is validated against a schema | every repo |
