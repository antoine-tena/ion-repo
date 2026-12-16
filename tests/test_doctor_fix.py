"""`ion repo doctor --fix` applies the safe fixes after one confirmation (ion-repo#T-99). Every
fix is a stub: nothing is ever installed."""

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from ion_repo import doctor, doctor_fix
from ion_repo.doctor import Finding, Level
from ion_repo.shell import KilnError
from ion_repo.versions import upgrade_command


def _finding(label: str, calls: list[str], *, error: Exception | None = None) -> Finding:
    def remedy() -> None:
        calls.append(label)
        if error:
            raise error

    return Finding(Level.WARN, label, "missing", "a command", remedy)


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> Callable[..., list[str]]:
    def answer(reply: str, *, tty: bool = True) -> list[str]:
        prompts: list[str] = []
        monkeypatch.setattr("sys.stdin.isatty", lambda: tty)

        def fake_input(prompt: str) -> str:
            prompts.append(prompt)
            return reply

        monkeypatch.setattr("builtins.input", fake_input)
        return prompts

    return answer


def test_one_yes_applies_every_fix_and_ion_repo_last(terminal: Callable[..., list[str]]) -> None:
    calls: list[str] = []
    prompts = terminal("y")
    manual = Finding(Level.WARN, "rulesets", "missing", "ion repo publish")

    doctor_fix.apply_fixes([_finding("ion-repo", calls), manual, _finding("Claude plugin", calls)])

    assert calls == ["Claude plugin", "ion-repo"]
    assert len(prompts) == 1


@pytest.mark.parametrize(("reply", "tty"), [("", True), ("n", True), ("y", False)])
def test_without_a_yes_at_a_terminal_nothing_is_applied(
    terminal: Callable[..., list[str]], reply: str, tty: bool
) -> None:
    calls: list[str] = []
    terminal(reply, tty=tty)

    doctor_fix.apply_fixes([_finding("pre-commit", calls)])

    assert calls == []


def test_a_failed_fix_does_not_stop_the_others(terminal: Callable[..., list[str]]) -> None:
    calls: list[str] = []
    terminal("y")
    findings = [
        _finding("pre-commit", calls, error=KilnError("no network")),
        _finding("Claude plugin", calls),
    ]

    with pytest.raises(KilnError, match="not fixed: pre-commit"):
        doctor_fix.apply_fixes(findings)

    assert calls == ["pre-commit", "Claude plugin"]


def test_a_missing_hook_is_repaired_by_runner_then_hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".pre-commit-config.yaml").write_text("repos: []\n")
    calls: list[object] = []
    monkeypatch.setattr("shutil.which", lambda name: f"/stub/{name}")
    monkeypatch.setattr(doctor_fix, "ensure_hook_runner", lambda: calls.append("runner"))
    monkeypatch.setattr(doctor_fix, "install_git_hooks", calls.append)

    finding = doctor._hook(tmp_path)
    assert finding.remedy
    finding.remedy()

    assert calls == ["runner", tmp_path]


def test_plugin_and_upgrade_have_no_remedy_without_their_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None if name == "claude" else name)
    monkeypatch.setattr(doctor_fix, "install_source", lambda: "folder")

    assert doctor_fix.plugin_remedy() is None
    assert doctor_fix.upgrade_remedy("v9.9.9") is None


def test_the_upgrade_runs_the_printed_command(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[str] = []

    def fake_run(command: str, **_: object) -> subprocess.CompletedProcess[str]:
        ran.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr("shutil.which", lambda name: name)
    monkeypatch.setattr(doctor_fix, "install_source", lambda: "git")
    monkeypatch.setattr("subprocess.run", fake_run)

    remedy = doctor_fix.upgrade_remedy("v9.9.9")
    assert remedy
    remedy()

    assert ran == [upgrade_command("v9.9.9")]
