"""`/repo:release` proves the host deployed, with a stub in place of `wrangler`."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/repo/scripts/deployment_started.py"
TAG_DATE = "2026-12-16T10:00:00+00:00"


@pytest.fixture
def released(tmp_path: Path) -> Path:
    env = {"GIT_COMMITTER_DATE": TAG_DATE, "PATH": "/usr/bin:/bin"}
    for args in (
        ["init", "-q"],
        ["commit", "-q", "--allow-empty", "-m", "feat: x"],
        ["tag", "-a", "v0.4.0", "-m", "Release v0.4.0"],
    ):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, *args], cwd=tmp_path, env=env, check=True)
    return tmp_path


def run(repo: Path, host_answer: str, code: int = 0) -> subprocess.CompletedProcess[str]:
    host = f"print({host_answer!r}); raise SystemExit({code})"
    return subprocess.run(
        [
            *(sys.executable, str(SCRIPT), "v0.4.0", "--wait", "0.2", "--every", "0.1"),
            *("--", sys.executable, "-c", host),
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def deployments(*dates: str) -> str:
    return json.dumps([{"id": date, "created_on": date} for date in dates])


def test_disconnected_git_build_is_reported(released: Path) -> None:
    result = run(released, deployments("2026-12-01T09:00:00.123456Z", "2026-11-20T09:00:00Z"))
    assert result.returncode == 1
    assert "no deployment started" in result.stdout
    assert "2026-12-01" in result.stdout


def test_worker_never_deployed_is_reported(released: Path) -> None:
    result = run(released, "[]")
    assert result.returncode == 1
    assert "no deployment started" in result.stdout


def test_deployment_after_the_tag_passes(released: Path) -> None:
    result = run(released, deployments("2026-12-01T09:00:00Z", "2026-12-16T10:00:40.5Z"))
    assert result.returncode == 0
    assert "2026-12-16T10:00:40" in result.stdout


@pytest.mark.parametrize(("answer", "code"), [("not logged in", 1), ("not json", 0)])
def test_unreadable_host_is_never_a_deployment(released: Path, answer: str, code: int) -> None:
    result = run(released, answer, code)
    assert result.returncode == 2
    assert "cannot read" in result.stdout
