<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Containers

[The Ion standard](README.md) · [Docs](../README.md)

Images and the way they run.

In a terminal: `ion repo standard --theme containers`.

## Scored

### CURRENT-DEBIAN

Images built on the current Debian stable (13, trixie).

An older Debian has left regular security support; images inherit every unfixed package.

- Applies to: containers (tool)
- Found: by a script
- Closed: `ion repo fix --rule CURRENT-DEBIAN`
- Source: <https://www.debian.org/releases/> (docs, checked 2026-10-20)

### HARDENED-CONTAINERS

Compose services read-only, every capability dropped, no privilege escalation.

What a broken-into container can reach depends on what it was allowed.

- Applies to: containers (tool)
- Found: by a script
- Closed: `ion repo fix --rule HARDENED-CONTAINERS`
- Source: <https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html> (advisory, checked 2026-10-20)
- Source: <https://docs.docker.com/reference/compose-file/services/> (docs, checked 2026-10-20)

### NON-ROOT-CONTAINERS

Container images switch to a non-root user.

A process that breaks out of a root container is root on what it reaches; a service rarely needs it.

- Applies to: containers (tool)
- Found: by a script
- Closed: `ion repo fix --rule NON-ROOT-CONTAINERS`
- Source: <https://docs.docker.com/build/building/best-practices/> (docs, checked 2026-10-19)
