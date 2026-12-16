"""The engine setting: which of Copier and ion-render a call reaches, and what it is sent."""

import json
import stat
from pathlib import Path
from typing import Any

import copier
import pytest

from ion_repo import engine
from ion_repo.shell import KilnError


def _fake_binary(bin_dir: Path, *, exit_code: int, response: str) -> Path:
    """An `ion-render` that records its command and request, then answers `response`."""
    bin_dir.mkdir()
    recorded = bin_dir / "request"
    script = bin_dir / "ion-render"
    script.write_text(
        f'#!/bin/sh\necho "$1" > {recorded}.command\n/bin/cat > {recorded}\n'
        f"echo '{response}'\nexit {exit_code}\n"
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return recorded


@pytest.fixture
def use_ion_render(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setenv(engine.ENGINE_VARIABLE, engine.ION_RENDER)
    bin_dir = tmp_path / "bin"
    monkeypatch.setenv("PATH", str(bin_dir))
    return bin_dir


@pytest.fixture
def copier_calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[tuple[Any, ...]]:
    """The engine setting unset, on a machine without ion-render: what Copier receives."""
    monkeypatch.delenv(engine.ENGINE_VARIABLE, raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    calls: list[tuple[Any, ...]] = []
    for name in ("run_copy", "run_update"):
        monkeypatch.setattr(copier, name, lambda *args, **options: calls.append((args, options)))
    return calls


def test_a_copy_goes_to_copier_by_default(
    copier_calls: list[tuple[Any, ...]], tmp_path: Path
) -> None:
    engine.copy("src", tmp_path, data={"name": "demo"}, vcs_ref="v1", quiet=True, unsafe=False)
    options = {"data": {"name": "demo"}, "vcs_ref": "v1", "user_defaults": {}, "defaults": True}
    assert copier_calls == [(("src", tmp_path), {**options, "quiet": True, "unsafe": False})]


def test_an_update_goes_to_copier_by_default(
    copier_calls: list[tuple[Any, ...]], tmp_path: Path
) -> None:
    engine.update(tmp_path, data={}, vcs_ref="v2", exclude=["frozen.txt"], overwrite=True)
    options = {"data": {}, "vcs_ref": "v2", "exclude": ["frozen.txt"], "overwrite": True}
    assert copier_calls == [((tmp_path,), options)]


def test_a_copy_sends_the_contract_request(use_ion_render: Path, tmp_path: Path) -> None:
    recorded = _fake_binary(use_ion_render, exit_code=0, response='{"contract": 1}')
    engine.copy("https://x/t.git", tmp_path / "out", data={"name": "demo"}, vcs_ref="v1")
    assert recorded.with_suffix(".command").read_text().strip() == "render"
    assert json.loads(recorded.read_text()) == {
        "contract": 1,
        "template": {"url": "https://x/t.git", "ref": "v1"},
        "answers": {"name": "demo"},
        "defaults": {},
        "destination": str(tmp_path / "out"),
    }


def test_an_update_takes_the_url_from_the_answers(use_ion_render: Path, tmp_path: Path) -> None:
    recorded = _fake_binary(use_ion_render, exit_code=0, response='{"contract": 1}')
    engine.update(tmp_path, data={"size": "small"}, vcs_ref="v2", exclude=["frozen.txt"])
    assert json.loads(recorded.read_text()) == {
        "contract": 1,
        "project": str(tmp_path),
        "template": {"ref": "v2"},
        "changes": {"size": "small"},
        "defaults": {},
        "exclude": ["frozen.txt"],
    }


def test_an_error_of_ion_render_is_reported(use_ion_render: Path, tmp_path: Path) -> None:
    _fake_binary(use_ion_render, exit_code=1, response='{"error": {"message": "invalid answers"}}')
    with pytest.raises(KilnError, match="invalid answers"):
        engine.copy("src", tmp_path / "out", data={}, vcs_ref="v1")


def test_a_missing_binary_is_reported(use_ion_render: Path, tmp_path: Path) -> None:
    use_ion_render.mkdir()
    with pytest.raises(KilnError, match="no ion-render on the PATH"):
        engine.copy("src", tmp_path / "out", data={}, vcs_ref="v1")
