#!/usr/bin/env python3
"""Proof for `/repo:release` that the host deployed after the tag: a push can build nothing,
silently (a Git build still tied to the repo's old owner).

Usage: deployment_started.py vX.Y.Z -- <command listing the deployments as JSON>
(Cloudflare Workers: `wrangler deployments list --json`, each entry with `created_on`).
Exit 0: deployed since the tag. 1: nothing after the wait. 2: the host or the tag cannot be read.
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime


def _date(text: str) -> datetime:
    return datetime.fromisoformat(text.strip().replace("Z", "+00:00"))


def _output(command: list[str]) -> str:
    return subprocess.run(
        command, capture_output=True, text=True, check=True, timeout=60, stdin=subprocess.DEVNULL
    ).stdout


def _latest(command: list[str]) -> datetime | None:
    return max((_date(entry["created_on"]) for entry in json.loads(_output(command))), default=None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--wait", type=float, default=60, help="seconds before giving up")
    parser.add_argument("--every", type=float, default=10, help="seconds between two reads")
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    ref = f"refs/tags/{args.tag}"
    deadline = time.monotonic() + args.wait
    try:
        tagged = _date(_output(["git", "for-each-ref", "--format=%(creatordate:iso-strict)", ref]))
        while True:
            latest = _latest(args.command)
            if latest and latest >= tagged:
                print(f"deployment started: {latest.isoformat()}, after {args.tag}")
                return 0
            if time.monotonic() >= deadline:
                break
            time.sleep(args.every)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        detail = getattr(error, "stderr", None) or error
        print(f"cannot read the deployments, nothing proven: {str(detail).strip()}")
        return 2
    last = latest.isoformat() if latest else "none"
    print(
        f"no deployment started {args.wait:.0f} s after {args.tag}: the last one ({last}) is "
        "older than the tag"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
