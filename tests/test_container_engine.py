"""Container engine selection: podman first, Docker accepted without failing."""

import subprocess
from pathlib import Path

import pytest

from ion_repo import doctor
from ion_repo.ci.jobs import Services
from ion_repo.ci.services import OWNER_LABEL, remove_orphan_containers, running_services
from ion_repo.config import UserConfig
from ion_repo.dev import backing
from ion_repo.doctor import Level, workstation_findings
from ion_repo.shell import (
    KilnError,
    compose_command,
    compose_label,
    container_engine,
    require_container_engine,
)
from ion_repo.stack import Stack


def test_container_engine_prefers_podman_over_docker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ion_repo.shell.shutil.which", lambda name: f"/usr/bin/{name}")
    assert container_engine() == "podman"

    monkeypatch.setattr(
        "ion_repo.shell.shutil.which",
        lambda name: "/usr/bin/docker" if name == "docker" else None,
    )
    assert container_engine() == "docker"

    monkeypatch.setattr("ion_repo.shell.shutil.which", lambda _name: None)
    assert container_engine() is None
    with pytest.raises(KilnError, match="podman"):
        require_container_engine()


def test_compose_command_adapts_to_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compose = tmp_path / "compose.yaml"
    assert compose_command("podman", compose, "up", "-d") == [
        "podman-compose",
        "-f",
        str(compose),
        "up",
        "-d",
    ]
    assert compose_label("podman") == "podman-compose"
    assert compose_label("docker") == "docker compose"

    monkeypatch.setattr("ion_repo.shell.shutil.which", lambda _name: None)
    assert compose_command("docker", compose, "up", "-d") == [
        "docker",
        "compose",
        "-f",
        str(compose),
        "up",
        "-d",
    ]

    monkeypatch.setattr(
        "ion_repo.shell.shutil.which",
        lambda name: "/usr/bin/docker-compose" if name == "docker-compose" else None,
    )
    monkeypatch.setattr(
        "ion_repo.shell.subprocess.run",
        lambda *_a, **_kw: subprocess.CompletedProcess(["docker"], 1, "", ""),
    )
    assert compose_command("docker", compose, "up", "-d") == [
        "docker-compose",
        "-f",
        str(compose),
        "up",
        "-d",
    ]


def test_backing_services_run_on_docker_and_poll_state_health(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "compose.yaml").write_text(
        "services:\n  db:\n    container_name: demo-db\n", encoding="utf-8"
    )
    monkeypatch.setattr(
        "ion_repo.shell.shutil.which",
        lambda name: "/usr/bin/docker" if name == "docker" else None,
    )

    run_calls: list[list[str]] = []
    monkeypatch.setattr(backing, "run", lambda argv, _cwd: run_calls.append(list(argv)))

    inspect_calls: list[list[str]] = []
    health_polls = iter(["starting", "healthy"])

    def fake_subprocess_run(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        inspect_calls.append(argv)
        if argv[:3] == ["docker", "container", "inspect"]:
            return subprocess.CompletedProcess(argv, 1, "", "")
        if argv[:3] == ["docker", "inspect", "--format"]:
            fmt = argv[3]
            if ".Config.Healthcheck" in fmt:
                return subprocess.CompletedProcess(argv, 0, "yes\n", "")
            return subprocess.CompletedProcess(argv, 0, f"{next(health_polls)}\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr("ion_repo.dev.backing.subprocess.run", fake_subprocess_run)
    monkeypatch.setattr("ion_repo.dev.backing.time.sleep", lambda _s: None)

    backing.start_backing_services(tmp_path)

    expected = ["docker", "compose", "-f", str(tmp_path / "compose.yaml"), "up", "-d", "db"]
    assert run_calls == [expected]
    assert not any(call[:2] == ["docker", "healthcheck"] for call in inspect_calls)


def test_ci_services_use_docker_when_podman_is_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "ion_repo.shell.shutil.which",
        lambda name: "/usr/bin/docker" if name == "docker" else None,
    )
    monkeypatch.setattr("ion_repo.ci.services.free_port", lambda: 55432)

    calls: list[list[str]] = []

    def fake_run(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[:2] == ["docker", "ps"]:
            return subprocess.CompletedProcess(argv, 0, "orphan-db 999999\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr("ion_repo.ci.services.subprocess.run", fake_run)
    monkeypatch.setattr("ion_repo.ci.services.is_alive", lambda _pid: False)

    assert remove_orphan_containers() == 1
    # Docker's `.Labels` is one string: `index` on it fails, and no orphan would ever be found.
    assert calls[0][-1] == f'{{{{.Names}}}} {{{{.Label "{OWNER_LABEL}"}}}}'
    assert ["docker", "rm", "-f", "orphan-db"] in calls

    calls.clear()
    pg = Services(postgres="docker.io/library/postgres:16-alpine", redis="", database="app")
    with running_services(pg, "ci") as env:
        assert env == {"DATABASE_URL": "postgres://app:app_password@localhost:55432/app"}

    assert any(call[:2] == ["docker", "run"] for call in calls)
    assert any(call[:2] == ["docker", "exec"] for call in calls)
    assert ["docker", "rm", "-f", "ci-postgres"] in calls


def test_doctor_accepts_docker_without_failing_and_recommends_podman(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "ion_repo.doctor.shutil.which",
        lambda name: f"/usr/bin/{name}" if name != "podman" else None,
    )
    monkeypatch.setattr(doctor, "_latest_release", lambda: None)
    monkeypatch.setattr(
        doctor,
        "_completed",
        lambda cmd, cwd=None: subprocess.CompletedProcess(cmd, 0, f"{cmd[0]} version 27.0.0\n", ""),
    )
    stack = Stack(backend="django", frontend="nuxt", has_podman=True)

    findings = {f.label: f for f in workstation_findings(UserConfig(system="macos"), stack)}

    assert "podman" not in findings
    assert findings["docker"].level is Level.OK
    assert "podman recommended: rootless, no daemon" in findings["docker"].detail
