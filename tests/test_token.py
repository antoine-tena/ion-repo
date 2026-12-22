"""`ion repo token`: hidden paste prompt, local secret generation, and piping to tools."""

import getpass
import io
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest

from ion_repo import token
from ion_repo.shell import KilnError


def _init_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    return tmp_path


class _TtyInput(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_refuses_non_tty_stdin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO("secret\n"))

    with pytest.raises(KilnError, match="not a terminal"):
        token.run_token(repo, "pypi")


def test_saves_token_with_mask_chmod_600_and_git_exclude(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(sys, "stdin", _TtyInput())
    monkeypatch.setattr(getpass, "getpass", lambda _prompt="": "pypi-secret-12345")

    token.run_token(repo, "pypi")

    token_file = repo / ".pypi" / "token"
    assert token_file.read_text(encoding="utf-8") == "pypi-secret-12345"
    assert (token_file.stat().st_mode & 0o777) == 0o600
    assert ".pypi/" in (repo / ".git" / "info" / "exclude").read_text(encoding="utf-8").splitlines()
    out = capsys.readouterr().out
    assert "••••••" in out
    assert "(17 chars)" in out
    assert "✓ Token saved in .pypi/token" in out
    assert "pypi-secret-12345" not in out


def test_refuses_empty_paste(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(sys, "stdin", _TtyInput())
    monkeypatch.setattr(getpass, "getpass", lambda _prompt="": "   ")

    with pytest.raises(KilnError, match="empty paste"):
        token.run_token(repo, "pypi")
    assert not (repo / ".pypi" / "token").exists()


def test_trims_surrounding_spaces_and_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(sys, "stdin", _TtyInput())
    monkeypatch.setattr(getpass, "getpass", lambda _prompt="": "  tok_abc  ")

    token.run_token(repo, "stripe")

    assert (repo / ".stripe" / "token").read_text(encoding="utf-8") == "tok_abc"
    assert "Trimmed surrounding whitespace" in capsys.readouterr().out


@pytest.mark.parametrize(
    "pasted",
    [
        "read -rs -p 'Token: ' t",
        "secrets push .pypi/token",
        "line1\nline2",
    ],
)
def test_refuses_command_paste(
    pasted: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(sys, "stdin", _TtyInput())
    monkeypatch.setattr(getpass, "getpass", lambda _prompt="": pasted)

    with pytest.raises(KilnError, match="command"):
        token.run_token(repo, "pypi")
    assert not (repo / ".pypi" / "token").exists()


def test_to_command_pipes_without_writing_to_disk(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    monkeypatch.setattr(sys, "stdin", _TtyInput())
    monkeypatch.setattr(getpass, "getpass", lambda _prompt="": "cf_token_999")
    received: list[tuple[list[str], str | None]] = []

    def fake_run(
        args: list[str], *, input: str | None = None, text: bool = False, check: bool = False
    ) -> subprocess.CompletedProcess[str]:
        received.append((args, input))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)

    token.run_token(repo, "cloudflare", to_command="wrangler secret put API_KEY")

    assert received == [(["wrangler", "secret", "put", "API_KEY"], "cf_token_999")]
    assert not (repo / ".cloudflare" / "token").exists()
    assert "✓ Token sent to wrangler" in capsys.readouterr().out


def test_generate_saves_and_pipes_without_printing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path)
    received: list[str | None] = []

    real_run = subprocess.run

    def fake_run(
        args: list[str], *, input: str | None = None, **options: object
    ) -> subprocess.CompletedProcess[str]:
        if args[0] == "git":
            return cast(
                "subprocess.CompletedProcess[str]",
                real_run(args, input=input, **options),  # type: ignore[call-overload]
            )
        received.append(input)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)

    token.run_token(
        repo, "access", to_command="wrangler secret put ACCESS_CODE", generate_length=24
    )

    saved = (repo / ".access" / "token").read_text(encoding="utf-8")
    assert len(saved) == 24
    assert (repo / ".access" / "token").stat().st_mode & 0o777 == 0o600
    assert received == [saved]
    out = capsys.readouterr().out
    assert saved not in out
    assert "✓ Token saved in .access/token and sent to wrangler" in out
