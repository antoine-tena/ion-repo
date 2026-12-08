import json
import os
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def git_identity(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests à l'abri de la config git du poste, avec une identité comme sur la CI de GitHub
    qui n'en a pas : sinon un test qui passe ici échoue là-bas."""
    config = Path(tmp_path_factory.mktemp("git")) / "gitconfig"
    config.write_text("[user]\n\tname = Test\n\temail = test@example.com\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    # Copier mirrors each remote template in a cache keyed by URL: a test never fills the
    # machine's (a fake release tag there once followed the real GitHub address).
    monkeypatch.setenv("COPIER_CACHE_DIR", str(tmp_path_factory.mktemp("copier")))
    # The machine's kiln settings (`~/.config/kiln/config.toml`): a machine on the beta channel
    # changed what the session hook offers.
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("config")))
    # Never the machine's GitHub through gh: a test that needs settings gives its own.
    monkeypatch.setattr("kiln.grid.forge.ENABLED", False)


@pytest.fixture(scope="module")
def slake_probe() -> Iterator[Callable[..., dict[str, str]]]:
    """slake's probe, named by SLAKE_PROBE (`cargo build --release --example probe` in slake):
    one JSON request per line on its input, one JSON answer per line on its output."""
    with subprocess.Popen(
        [os.environ["SLAKE_PROBE"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as process:
        assert process.stdin is not None and process.stdout is not None
        requests, answers = process.stdin, process.stdout

        def ask(**request: object) -> dict[str, str]:
            requests.write(json.dumps(request) + "\n")
            requests.flush()
            return json.loads(answers.readline())

        yield ask
