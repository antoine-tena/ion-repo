import fcntl
import hashlib
import json
import os
import shutil
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture(autouse=True)
def git_identity(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests à l'abri de la config git du poste, avec une identité comme sur la CI de GitHub
    qui n'en a pas : sinon un test qui passe ici échoue là-bas."""
    config = Path(tmp_path_factory.mktemp("git")) / "gitconfig"
    config.write_text(
        "[user]\n\tname = Test\n\temail = test@example.com\n"
        # No background `git gc --auto` after Copier's `remote update`: its `worktree prune` removes
        # the mirror's empty `worktrees/` folder while the next `worktree add` creates it.
        "[gc]\n\tauto = 0\n[maintenance]\n\tauto = false\n"
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    # Copier mirrors each remote template in a cache keyed by URL: a test never fills the
    # machine's (a fake release tag there once followed the real GitHub address).
    monkeypatch.setenv("COPIER_CACHE_DIR", str(tmp_path_factory.mktemp("copier")))
    # The machine's ion-repo settings (`~/.config/ion-repo/config.toml`): a machine on the beta
    # channel changed what the session hook offers.
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("config")))
    # Its state (`~/.local/state/ion-repo`), which kiln's moves into at the first read.
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path_factory.mktemp("state")))
    # Never the machine's GitHub through gh: a test that needs settings gives its own.
    monkeypatch.setattr("ion_score.forge.ENABLED", False)


# --- Speed of the suite (T-180): copier renders the template many times, each with its own
# Jinja environment. Tests only: ion-repo itself keeps Jinja and copier as they are.

_COMPILED: dict[tuple[object, ...], object] = {}
_SYNTAX = (
    "block_start_string",
    "block_end_string",
    "variable_start_string",
    "variable_end_string",
    "comment_start_string",
    "comment_end_string",
    "line_statement_prefix",
    "line_comment_prefix",
    "trim_blocks",
    "lstrip_blocks",
    "newline_sequence",
    "keep_trailing_newline",
    "optimized",
    "is_async",
)


def _memoize_jinja_compile() -> None:
    """`Environment.compile` memoized for the whole worker, keyed by source, name, file name and
    the environment's syntax options and extensions: copier compiles every path and string again
    at each render (1,813 compilations for 591 paths on a Django + Nuxt render)."""
    from jinja2 import Environment

    original: Callable[..., Any] = Environment.compile  # its overloads reject a plain bool

    def compile_cached(
        self: Environment,
        source: Any,  # noqa: ANN401
        name: str | None = None,
        filename: str | None = None,
        raw: bool = False,
        defer_init: bool = False,
    ) -> Any:  # noqa: ANN401
        if not isinstance(source, str) or raw:
            return original(self, source, name, filename, raw, defer_init)
        autoescape = self.autoescape
        key = (
            source,
            name,
            filename,
            defer_init,
            tuple(getattr(self, option) for option in _SYNTAX),
            tuple(sorted(self.extensions)),
            autoescape if isinstance(autoescape, bool) else id(autoescape),
            self.undefined,
            id(self.finalize),
        )
        if key not in _COMPILED:
            _COMPILED[key] = original(self, source, name, filename, raw, defer_init)
        return _COMPILED[key]

    Environment.compile = compile_cached  # type: ignore[method-assign]


_memoize_jinja_compile()

_PLAIN_OPTIONS = {"data", "defaults", "vcs_ref", "quiet"}


def _answers_key(source: Path, options: dict[str, Any]) -> str:
    data = json.dumps(options.get("data") or {}, sort_keys=True, default=str)
    return hashlib.sha256(f"{source}\0{options.get('vcs_ref')}\0{data}".encode()).hexdigest()


@pytest.fixture(scope="session", autouse=True)
def render_cache(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Each set of answers rendered once for the whole run, shared by the xdist workers, then
    copied into the test's own directory: a test that edits its render edits its own copy.
    Only the plain call (this repo's template, `defaults`, answers by `data`, an empty or
    missing destination); any other call goes to copier as it is."""
    import copier

    base = tmp_path_factory.getbasetemp()
    shared = base.parent if os.environ.get("PYTEST_XDIST_WORKER") else base
    cache = shared / "render-cache"
    cache.mkdir(exist_ok=True)
    real = copier.run_copy
    repo = Path(__file__).resolve().parent.parent

    def run_copy(
        src_path: str,
        dst_path: str | Path = ".",
        *args: Any,  # noqa: ANN401
        **options: Any,  # noqa: ANN401
    ) -> Any:  # noqa: ANN401
        destination = Path(dst_path)
        plain = (
            not args
            and set(options) <= _PLAIN_OPTIONS
            and options.get("defaults") is True
            and Path(src_path).resolve() == repo
            and (not destination.exists() or not any(destination.iterdir()))
        )
        if not plain:
            return real(src_path, dst_path, *args, **options)
        entry = cache / _answers_key(repo, options)
        with (cache / f"{entry.name}.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not entry.is_dir():
                partial = cache / f"{entry.name}.partial"
                shutil.rmtree(partial, ignore_errors=True)
                real(src_path, partial, *args, **options)  # an error here is cached nowhere
                partial.rename(entry)
        shutil.copytree(entry, destination, symlinks=True, dirs_exist_ok=True)
        return None

    copier.run_copy = run_copy
    try:
        yield
    finally:
        copier.run_copy = real


@pytest.fixture(scope="module")
def ion_render_probe() -> Iterator[Callable[..., dict[str, str]]]:
    """ion-render's probe, named by ION_RENDER_PROBE (`cargo build --release --example probe` in
    ion-render): one JSON request per line on its input, one JSON answer per line on its output."""
    with subprocess.Popen(
        [os.environ["ION_RENDER_PROBE"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as process:
        assert process.stdin is not None and process.stdout is not None
        requests, answers = process.stdin, process.stdout

        def ask(**request: object) -> dict[str, str]:
            requests.write(json.dumps(request) + "\n")
            requests.flush()
            answer: dict[str, str] = json.loads(answers.readline())
            return answer

        yield ask
