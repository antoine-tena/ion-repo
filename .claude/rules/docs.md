---
paths:
  - "README*.md"
  - "ROADMAP*.md"
  - "docs/*.md"
  - "docs/standard/**"
  - "scripts/standard_pages.py"
  - "docs/assets/**"
  - "scripts/screenshots.py"
  - "scripts/social_preview.py"
  - "scripts/demo_shell.sh"
  - "scripts/shrink_demo.sh"
  - "scripts/roadmap.py"
  - "tests/test_docs.py"
---

# ion-repo's showcase: README, reference, images

antoine's request: the README, "the best in the world", fully up to date from one release to the
next. It shows ion-repo in few words and real images (like uv, ruff, Bun); the reference
(`docs/reference.md`) holds everything else. `tests/test_docs.py` fails
if:
- the roadmap (`ROADMAP.md`) no longer shows the backlog's plan, or the README no
  longer cites it;
- the reference misses a command, an option, a `ion repo set` setting, a plugin, a skill, a
  hook or a reusable workflow;
- a guide of `docs/` (getting started, score, fix…, `comparison.md`) cites a command, an option or a
  page that doesn't exist, or is missing from the index `docs/README.md`;
- the pages of the Ion standard (`docs/standard/`) differ from what `scripts/standard_pages.py` draws
  from ion-score's rule files (rerun it when ion-score moves in `uv.lock`);
- the README cites a command that doesn't exist or doesn't link to its reference;
- an image of `docs/assets/` differs from what `scripts/screenshots.py` draws from ion-repo's real
  outputs (the welcome screen, `ion repo standard`, a rule, `ion repo update`'s note, a release's diagram in
  light and dark);
- the docs cite ion-repo at another version than `pyproject.toml`'s;
- a recorded demo types a command or an option that no longer exists, or weighs 5 MB or more;
- the README PyPI publishes keeps a relative image or link (the build points them at the
  release's tag on GitHub, `hatch-fancy-pypi-readme` in `pyproject.toml`);
- a README carries the marks of AI text that Hacker News readers pick up: em dash, a bullet
  opened in bold or with an emoji, a salesman's word (*seamless*, *powerful*…).

`ion repo version cut` moves the cited version forward, and refuses to tag the first candidate of a
release whose README and reference didn't change (unless
`<!-- readme: unchanged, why -->` in its entry). Images are looked at in a real browser before
they're committed (`textLength` and spaces only render right there).

**Demos** (`docs/assets/kiln-new.gif`, `kiln-rescue.gif`) are re-recorded before each candidate
when what they show changed: `vhs docs/assets/<demo>.tape` (vhs, ttyd and ffmpeg, installed
outside any package manager in `~/.cache/kiln-demo-tools/bin`, about 190 MB, to put in front of
`PATH`; `kiln-rescue` runs a real Claude Code, 5 to 10 minutes of session per recording, then
`scripts/shrink_demo.sh` brings it under 5 MB).

**One promise everywhere** (README, GitHub's "About", PyPI summary, share image), chosen by
antoine: "Claude Code's workshop", then "Start every new project, and rescue every old one, like
a senior engineer would — even if you're not one.", and under it "Make Claude Code build
production-grade repos, bring yours up to that grade, and keep them that way." An old repo to
bring up to grade counts as much as a new one (`ion repo adopt`, then v0.5.0's score and fixes). The
text posted on Hacker News, title and answers included, is written by hand by antoine (the
forum's rule).
