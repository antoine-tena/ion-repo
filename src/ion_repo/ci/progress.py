"""Progress of a running `ion repo ci`, for the status line: steps done over all steps.

One JSON file per replayed commit, `<cache>/<repo>-<sha>.progress` (`pid`, `sha`, `done`,
`total`), rewritten atomically after each step and removed at the end; the status line reads it
on each refresh, ignores it once its PID is dead, and shows the slowest run when two replay the
same repo.
"""

import json
import os
import threading
from pathlib import Path


class Progress:
    def __init__(self, path: Path, sha: str, total: int) -> None:
        self.path, self.sha, self.total, self.done = path, sha, total, 0
        self._lock = threading.Lock()
        self._write()

    def advance(self, count: int = 1) -> None:
        with self._lock:
            self.done = min(self.total, self.done + count)
            self._write()

    def close(self) -> None:
        self.path.unlink(missing_ok=True)

    def _write(self) -> None:
        data = {"pid": os.getpid(), "sha": self.sha, "done": self.done, "total": self.total}
        temporary = self.path.with_suffix(".progress.tmp")
        temporary.write_text(json.dumps(data))
        temporary.replace(self.path)
