import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ion_repo import cli, desktop
from ion_repo.shell import KilnError


def _fake_run(
    calls: list[tuple[list[str], bool]],
    *,
    wsl_w: str = r"\\wsl.localhost\Ubuntu\tmp\report.pdf",
    wsl_u: str = "/mnt/c/Program Files/Mozilla Firefox/firefox.exe",
    reg_stdout: str = "",
    reg_rc: int = 1,
) -> object:
    def runner(cmd: list[str], **kwargs: object) -> SimpleNamespace:
        calls.append((cmd, bool(kwargs.get("check", False))))
        if cmd[0] == "wslpath" and cmd[1] == "-w":
            return SimpleNamespace(returncode=0, stdout=f"{wsl_w}\n", stderr="")
        if cmd[0] == "wslpath" and cmd[1] == "-u":
            return SimpleNamespace(returncode=0, stdout=f"{wsl_u}\n", stderr="")
        if cmd[0] == "reg.exe":
            return SimpleNamespace(returncode=reg_rc, stdout=reg_stdout, stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    return runner


def test_missing_file_fails_without_opening(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[tuple[list[str], bool]] = []
    launched: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", _fake_run(calls))
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **_: launched.append(cmd))

    with pytest.raises(KilnError, match="path not found"):
        desktop.open_target(str(tmp_path / "missing.pdf"), system="wsl")

    assert calls == []
    assert launched == []


def test_wsl_opens_url_in_default_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], bool]] = []
    monkeypatch.setattr(subprocess, "run", _fake_run(calls))

    desktop.open_target("http://localhost:3000", system="wsl")

    assert calls == [
        (["rundll32.exe", "url.dll,FileProtocolHandler", "http://localhost:3000"], True)
    ]


def test_wsl_translates_file_path_and_opens_with_windows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    pdf = tmp_path / "report.pdf"
    pdf.write_text("pdf")
    calls: list[tuple[list[str], bool]] = []
    win_path = r"\\wsl.localhost\Ubuntu\tmp\report.pdf"
    monkeypatch.setattr(subprocess, "run", _fake_run(calls, wsl_w=win_path))

    desktop.open_target(str(pdf), system="wsl")

    assert calls == [
        (["wslpath", "-w", str(pdf.resolve())], True),
        (["rundll32.exe", "url.dll,FileProtocolHandler", win_path], True),
    ]


def test_wsl_opens_folder_in_explorer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: list[tuple[list[str], bool]] = []
    win_dir = r"\\wsl.localhost\Ubuntu\tmp\folder"
    monkeypatch.setattr(subprocess, "run", _fake_run(calls, wsl_w=win_dir))

    desktop.open_target(str(tmp_path), system="wsl")

    assert calls == [
        (["wslpath", "-w", str(tmp_path.resolve())], True),
        (["explorer.exe", win_dir], False),
    ]


def test_wsl_with_firefox_reads_registry_and_launches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[list[str], bool]] = []
    launched: list[list[str]] = []
    reg_out = (
        "HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\firefox.exe\n"
        "    (Default)    REG_SZ    C:\\Program Files\\Mozilla Firefox\\firefox.exe\n"
    )
    wsl_exe = "/mnt/c/Program Files/Mozilla Firefox/firefox.exe"
    monkeypatch.setattr(
        subprocess, "run", _fake_run(calls, wsl_u=wsl_exe, reg_stdout=reg_out, reg_rc=0)
    )
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **_: launched.append(cmd))

    desktop.open_target("https://example.com", browser="firefox", system="wsl")

    assert launched == [[wsl_exe, "https://example.com"]]


def test_wsl_with_unknown_browser_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], bool]] = []
    monkeypatch.setattr(subprocess, "run", _fake_run(calls, reg_rc=1))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(KilnError, match="browser not found on Windows"):
        desktop.open_target("https://example.com", browser="waterfox", system="wsl")


def test_macos_opens_default_and_named_browser(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[tuple[list[str], bool]] = []
    monkeypatch.setattr(subprocess, "run", _fake_run(calls))

    desktop.open_target(str(tmp_path), system="macos")
    desktop.open_target("https://example.com", browser="firefox", system="macos")

    assert calls == [
        (["open", str(tmp_path.resolve())], True),
        (["open", "-a", "firefox", "https://example.com"], True),
    ]


def test_linux_opens_default_and_named_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], bool]] = []
    launched: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", _fake_run(calls))
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **_: launched.append(cmd))
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/firefox" if name == "firefox" else None
    )

    desktop.open_target("https://example.com", system="linux")
    desktop.open_target("https://example.com", browser="firefox", system="linux")

    assert calls == [(["xdg-open", "https://example.com"], True)]
    assert launched == [["/usr/bin/firefox", "https://example.com"]]


def test_cli_dispatches_open_command(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[tuple[str, str | None]] = []
    monkeypatch.setattr(
        desktop,
        "open_target",
        lambda target, *, browser=None: received.append((target, browser)),
    )
    monkeypatch.setattr(
        sys, "argv", ["ion-repo", "open", "https://example.com", "--with", "firefox"]
    )

    cli.main()

    assert received == [("https://example.com", "firefox")]


def test_reads_the_registry_of_a_french_windows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """reg.exe writes in the console's code page: "défaut" is not valid UTF-8."""
    reg = tmp_path / "reg.exe"
    reg.write_text(
        "#!/bin/sh\nprintf '    (par d\\202faut)    REG_SZ    /mnt/c/firefox.exe\\r\\n'\n"
    )
    reg.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")

    assert desktop.find_windows_browser("firefox") == "/mnt/c/firefox.exe"


def test_wsl_opens_a_store_browser_by_its_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """A Store package's executable is not runnable from WSL: Windows starts it by name."""
    exe = "/mnt/c/Program Files/WindowsApps/Mozilla.Firefox_1/firefox.exe"
    reg_out = f"    (Default)    REG_SZ    {exe}\r\n"
    calls: list[tuple[list[str], bool]] = []
    launched: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", _fake_run(calls, reg_stdout=reg_out, reg_rc=0))
    monkeypatch.setattr(subprocess, "Popen", lambda cmd, **_: launched.append(cmd))

    desktop.open_target("https://example.com/?q=l'arbre&n=1", browser="firefox", system="wsl")

    assert launched == [
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            "Start-Process -FilePath 'firefox.exe' "
            "-ArgumentList '\"https://example.com/?q=l''arbre&n=1\"'",
        ]
    ]
