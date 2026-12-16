"""Exports `ion-repo-ci`, the public satellite of the private ion-repo (ion-repo#T-482), into a new
folder: `uv run python scripts/export_ci.py DEST [--version vX.Y.Z]`. `--pin TAG=SHA` instead
records the satellite's commit at a release in `copier.yml` (`ci_pins`), after it was pushed.
`docs/ion-repo-ci.md` gives the whole release sequence."""

import argparse
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ion_repo import ci_export  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", nargs="?", type=Path, help="folder to write (new or empty)")
    parser.add_argument("--version", help="release tag, by default `v` + pyproject's version")
    parser.add_argument("--pin", metavar="TAG=SHA", help="record the satellite's commit at TAG")
    arguments = parser.parse_args()
    if arguments.pin:
        tag, _, sha = arguments.pin.partition("=")
        if not re.fullmatch(r"v\d+\.\d+\.\d+(-rc\.\d+)?", tag) or not re.fullmatch(
            r"[0-9a-f]{40}", sha
        ):
            parser.error("--pin wants vX.Y.Z=<40-hex commit>")
        ci_export.record_pin(ROOT / "copier.yml", tag, sha)
        return 0
    if arguments.dest is None:
        parser.error("a destination folder")
    version = arguments.version
    if version is None:
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        version = f"v{project['version']}"
    for name in ci_export.export(ROOT, arguments.dest, version):
        print(name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
