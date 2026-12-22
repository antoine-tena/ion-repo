"""Tests for content-keyed job verdicts in `ion repo ci`."""

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from ion_repo.ci import runner
from ion_repo.ci.jobs import plan_job
from ion_repo.ci.verdict import JobOutcome
from ion_repo.ci.verdict_cache import (
    MAX_AGE_SECONDS,
    is_cacheable,
    job_content_hash,
    kept_verdicts,
    read_cached_verdict,
    write_cached_verdict,
)
from ion_repo.ci.workflow import Job


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
    ).stdout.strip()


def _commit_files(repo: Path, files: dict[str, str], message: str) -> str:
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _init_repo(repo: Path, files: dict[str, str]) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    return _commit_files(repo, files, "init")


FOLDERS = ("backend", "frontend")


def test_job_content_hash_ignores_unrelated_files(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    sha1 = _init_repo(
        repo,
        {
            "backend/app.py": "print(1)\n",
            "frontend/app.ts": "export const x = 1;\n",
            "CHANGELOG.md": "## v1\n",
        },
    )
    django_plan = plan_job(Job("backend", "django"))
    pnpm_plan = plan_job(Job("frontend", "pnpm"))

    h_back_1 = job_content_hash(repo, sha1, django_plan, FOLDERS)
    h_front_1 = job_content_hash(repo, sha1, pnpm_plan, FOLDERS)

    sha2 = _commit_files(repo, {"CHANGELOG.md": "## v1\n- note\n"}, "changelog")
    assert job_content_hash(repo, sha2, django_plan, FOLDERS) == h_back_1
    assert job_content_hash(repo, sha2, pnpm_plan, FOLDERS) == h_front_1

    sha3 = _commit_files(repo, {"frontend/app.ts": "export const x = 2;\n"}, "front")
    assert job_content_hash(repo, sha3, django_plan, FOLDERS) == h_back_1
    assert job_content_hash(repo, sha3, pnpm_plan, FOLDERS) != h_front_1

    sha4 = _commit_files(repo, {"backend/app.py": "print(2)\n"}, "back")
    assert job_content_hash(repo, sha4, django_plan, FOLDERS) != h_back_1


def test_job_content_hash_tracks_job_inputs(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    sha = _init_repo(repo, {"backend/app.py": "print(1)\n"})
    plan_a = plan_job(Job("backend", "django", {"mypy": "true"}))
    plan_b = plan_job(Job("backend", "django", {"mypy": "false"}))
    assert job_content_hash(repo, sha, plan_a) != job_content_hash(repo, sha, plan_b)


def test_cached_verdict_round_trip_and_invalid_entries(tmp_path: Path) -> None:
    store = tmp_path / "verdicts"
    assert read_cached_verdict(store, "abc") is None

    write_cached_verdict(store, "abc", "1234567890abcdef", "backend")
    assert read_cached_verdict(store, "abc") == "1234567890abcdef"

    (store / "bad.json").write_text("{not json", encoding="utf-8")
    assert read_cached_verdict(store, "bad") is None

    (store / "failed.json").write_text(
        json.dumps({"sha": "1234", "job": "backend", "is_success": False}), encoding="utf-8"
    )
    assert read_cached_verdict(store, "failed") is None


def test_run_local_ci_reuses_unchanged_job_verdicts_unless_cold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ci_cache = tmp_path / "demo", tmp_path / "cache"
    sha1 = _init_repo(
        repo,
        {
            ".github/workflows/ci.yml": (
                "jobs:\n"
                "  backend:\n"
                "    uses: antoine-tena/ion-repo/.github/workflows/django.yml@v0.5.0\n"
                "  frontend:\n"
                "    uses: antoine-tena/ion-repo/.github/workflows/pnpm.yml@v0.5.0\n"
            ),
            "backend/app.py": "print(1)\n",
            "frontend/app.ts": "export const a = 1;\n",
            "CHANGELOG.md": "## v1\n",
        },
    )
    monkeypatch.setattr(runner, "CACHE_DIR", ci_cache)
    monkeypatch.setattr(runner, "LEGACY_CACHE_DIR", tmp_path / "legacy")
    monkeypatch.setattr(runner, "require_tools", lambda *_tools: None)
    monkeypatch.setattr(runner, "remove_orphan_containers", lambda: 0)
    monkeypatch.setattr(runner, "record_verdict", lambda *_args: None)
    monkeypatch.setattr(runner, "_preparation_steps", lambda *_args: [])

    ran: list[str] = []

    def fake_run_lanes(plans: list[object], _workspace: object) -> list[JobOutcome]:
        names = [plan.job.name for plan in plans]  # type: ignore[attr-defined]
        ran.extend(names)
        return [JobOutcome(name, is_success=True) for name in names]

    monkeypatch.setattr(runner, "run_lanes", fake_run_lanes)

    verdict1 = runner.run_local_ci(repo, sha1, frozenset(), should_push=False, should_keep=False)
    assert verdict1.is_success
    assert ran == ["backend", "frontend"]

    # Touch only frontend: backend must keep its verdict, frontend must replay.
    ran.clear()
    sha2 = _commit_files(repo, {"frontend/app.ts": "export const a = 2;\n"}, "update front")
    verdict2 = runner.run_local_ci(repo, sha2, frozenset(), should_push=False, should_keep=False)
    assert verdict2.is_success
    assert ran == ["frontend"]

    # Touch only CHANGELOG.md: both backend and frontend keep their verdicts.
    ran.clear()
    sha3 = _commit_files(repo, {"CHANGELOG.md": "## v1\n- note\n"}, "note")
    verdict3 = runner.run_local_ci(repo, sha3, frozenset(), should_push=False, should_keep=False)
    assert verdict3.is_success
    assert ran == []

    # --cold ignores cached job verdicts and replays everything.
    ran.clear()
    verdict4 = runner.run_local_ci(
        repo, sha3, frozenset(), should_push=False, should_keep=False, is_cold=True
    )
    assert verdict4.is_success
    assert ran == ["backend", "frontend"]


def test_a_file_outside_the_job_folder_replays_the_job(tmp_path: Path) -> None:
    """A back's test may read the compose file or a root script: only the other side's folder and
    the docs are known not to matter."""
    repo = tmp_path / "repo"
    sha1 = _init_repo(repo, {"backend/app.py": "1\n", "compose.yaml": "services: {}\n"})
    plan = plan_job(Job("backend", "django"))
    before = job_content_hash(repo, sha1, plan, FOLDERS)

    sha2 = _commit_files(repo, {"docs/guide.md": "x\n"}, "docs")
    assert job_content_hash(repo, sha2, plan, FOLDERS) == before
    sha3 = _commit_files(repo, {"compose.yaml": "services: {db: {}}\n"}, "compose")
    assert job_content_hash(repo, sha3, plan, FOLDERS) != before


@pytest.mark.parametrize("kind", ["security", "secrets", "charter", "securite", "charte"])
def test_a_job_that_answers_for_more_than_the_files_is_always_replayed(kind: str) -> None:
    assert not is_cacheable(plan_job(Job(kind, kind)))
    assert is_cacheable(plan_job(Job("backend", "django")))
    assert not is_cacheable(plan_job(Job("deps", "inline", commands=("uv audit",))))


def test_a_verdict_older_than_a_week_is_forgotten(tmp_path: Path) -> None:
    write_cached_verdict(tmp_path, "abc", "1234567890abcdef", "backend")
    old = time.time() - MAX_AGE_SECONDS - 60
    os.utime(tmp_path / "abc.json", (old, old))
    assert read_cached_verdict(tmp_path, "abc") is None


def test_the_front_is_built_again_for_a_job_that_reads_its_build(tmp_path: Path) -> None:
    front = plan_job(Job("frontend", "pnpm"))
    end_to_end = plan_job(Job("e2e", "inline", commands=("pnpm test:e2e",)))
    write_cached_verdict(tmp_path, "front", "1234567890abcdef", "frontend")
    hashes = {"frontend": "front", "e2e": "e2e"}

    assert kept_verdicts(tmp_path, [front], hashes) == {"frontend": "1234567890abcdef"}
    assert kept_verdicts(tmp_path, [front, end_to_end], hashes) == {}
