"""ion-render against Copier: the template rendered by both with the same answers gives the same
tree, byte for byte, modes and empty directories included, and ion-render's response says what
Copier recorded and wrote (ion-render#T-09).

ion-render (antoine-tena/ion-render) is the template engine meant to replace Copier in ion-repo.
The bench runs when ION_RENDER names its binary, built by `cargo build --release` in ion-render:
`ION_RENDER=~/code/Ion/render/ion-render/target/release/ion-render uv run pytest
tests/test_render_parity.py`.
"""

import difflib
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path
from typing import Any, NamedTuple

import copier
import pytest
import yaml
from test_template import ANSWERS, PODMAN_STACKS, STACKS, TEMPLATE_DIR

ION_RENDER = os.environ.get("ION_RENDER", "")
pytestmark = pytest.mark.skipif(not ION_RENDER, reason="ION_RENDER names no ion-render binary")

# What a render reads: the questions, the macros, the files.
TEMPLATE_PARTS = ("copier.yml", "macros.jinja", "instructions.jinja", "template")
# git away from the machine's config (hooks, signing) and with an identity, as on GitHub's CI.
GIT_ENVIRONMENT = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
GIT_IDENTITY = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
DIFF_LINES = 30


def stack(backend: str, frontend: str, **extra_answers: object) -> dict[str, object]:
    return {**ANSWERS, "backend": backend, "frontend": frontend, **extra_answers}


RENDERED: dict[str, dict[str, Any]] = {
    **{f"{back}-{front}": stack(back, front) for back, front in STACKS},
    **{f"podman-{back}-{front}": stack(back, front, podman=True) for back, front in PODMAN_STACKS},
    "adopt-none-none": stack("none", "none", kept=[".gitignore", "README.md", "backend"]),
    "adopt-django": {**ANSWERS, "kept": ["backend", "CLAUDE.md"]},
    "tiny": {**ANSWERS, "size": "tiny"},
    "agents": {**ANSWERS, "agents": ["claude", "codex", "gemini"]},
    "no-agent": {**ANSWERS, "agents": []},
    "medium": {**ANSWERS, "size": "medium"},
    "large": stack("fastapi", "next", size="large"),
    "vps-django": {**ANSWERS, "deploy": "vps", "podman": True},
    "vps-streamlit": stack(
        "data", "streamlit", deploy="vps", podman=True, vps_host="deploy@198.51.100.7"
    ),
    "vercel": {**ANSWERS, "frontend_deploy": "vercel"},
    "french": {**ANSWERS, "language": "fr"},
    "custom-language": {
        **ANSWERS,
        "language": "fr",
        "language_custom": True,
        "language_commits": "en",
        "language_ui": "en",
    },
    "java-no-owner": stack("java", "none", owner="", team=[]),
    "java-owner": stack("java", "astro", owner="Some-Org"),
    "site": {**ANSWERS, "project_type": "site"},
    "dashboard": {**ANSWERS, "project_type": "dashboard"},
    "cli-type": {**ANSWERS, "project_type": "cli"},
    "settings": {
        **ANSWERS,
        "serena": True,
        "compact_window": "1000000",
        "ci_runner": "github",
        "statusline_ci": False,
        "prod_health_url": "https://api.example.com/health",
        "timezone": "Europe/Paris",
    },
    "user-defaults": {"name": "demo"},
    "minimal": {"name": "my-app"},
    "bot-weekly": {**ANSWERS, "update_bot": "weekly"},
    "bot-monthly": stack("java", "nuxt", update_bot="monthly"),
    "dirs": {**ANSWERS, "backend_dir": "api", "frontend_dir": "web"},
    "dirs-adopt": {**ANSWERS, "backend_dir": "server", "kept": ["server"]},
}
# The machine's defaults (`user_defaults`), under ion-repo's answers.
USER_DEFAULTS: dict[str, dict[str, Any]] = {
    "user-defaults": {
        "owner": "someone",
        "team": ["someone", "other"],
        "timezone": "Europe/Paris",
        "language": "fr",
    },
}
# Answers Copier refuses, by the question it refuses.
REFUSED: dict[str, dict[str, Any]] = {
    "name": {**ANSWERS, "name": "Demo"},
    "podman": stack("cli", "none", podman=True),
    "backend": {**ANSWERS, "backend": "rails"},
    "compact_window": {**ANSWERS, "compact_window": 5},
}


class TemplateRepo(NamedTuple):
    root: Path
    commit: str


def git(directory: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *GIT_IDENTITY, "-C", str(directory), *arguments],
        env=GIT_ENVIRONMENT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


@pytest.fixture(scope="module")
def template_repo(tmp_path_factory: pytest.TempPathFactory) -> TemplateRepo:
    """The template as the working tree has it, committed alone in a new repository: both
    engines read that commit, uncommitted changes included, and record the same `_commit`."""
    root = tmp_path_factory.mktemp("template")
    listed = git(TEMPLATE_DIR, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    for relative in listed.split("\0"):
        source = TEMPLATE_DIR / relative
        # A file deleted from the working tree is still listed until it is committed.
        if relative.startswith(TEMPLATE_PARTS) and source.is_file():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, root / relative)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "template")
    return TemplateRepo(root, git(root, "describe", "--tags", "--always").strip())


def render_with_copier(
    template: TemplateRepo,
    destination: Path,
    answers: dict[str, Any],
    user_defaults: dict[str, Any],
) -> None:
    copier.run_copy(
        str(template.root),
        destination,
        data=answers,
        user_defaults=user_defaults,
        defaults=True,
        vcs_ref="HEAD",
        quiet=True,
        unsafe=False,
    )


def render_with_ion_render(
    template: TemplateRepo,
    destination: Path,
    answers: dict[str, Any],
    user_defaults: dict[str, Any],
) -> subprocess.CompletedProcess[str]:
    request = {
        "contract": 1,
        "template": {"url": str(template.root), "ref": template.commit},
        "answers": answers,
        "defaults": user_defaults,
        "destination": str(destination),
        "cache": str(destination.parent / "ion-render-cache"),
    }
    return subprocess.run(
        [ION_RENDER, "render"],
        input=json.dumps(request),
        capture_output=True,
        text=True,
        check=False,
    )


def snapshot(root: Path) -> dict[str, tuple[str, int, bytes]]:
    """Every entry under `root`: whether it is a directory, its mode, a file's content."""
    entries = {}
    for path in sorted(root.rglob("*")):
        kind = "directory" if path.is_dir() else "file"
        content = path.read_bytes() if kind == "file" else b""
        mode = stat.S_IMODE(path.stat().st_mode)
        entries[path.relative_to(root).as_posix()] = (kind, mode, content)
    return entries


def content_diff(expected: bytes, actual: bytes) -> str:
    lines = difflib.unified_diff(
        expected.decode(errors="replace").splitlines(),
        actual.decode(errors="replace").splitlines(),
        "copier",
        "ion-render",
        lineterm="",
        n=1,
    )
    return "\n".join(list(lines)[:DIFF_LINES])


def differences(
    by_copier: dict[str, tuple[str, int, bytes]], by_ion_render: dict[str, tuple[str, int, bytes]]
) -> list[str]:
    found = [
        f"only Copier writes {path}" for path in sorted(by_copier.keys() - by_ion_render.keys())
    ]
    found += [
        f"only ion-render writes {path}" for path in sorted(by_ion_render.keys() - by_copier.keys())
    ]
    for path in sorted(by_copier.keys() & by_ion_render.keys()):
        kind, mode, content = by_copier[path]
        ion_render_kind, ion_render_mode, ion_render_content = by_ion_render[path]
        if (kind, mode) != (ion_render_kind, ion_render_mode):
            found.append(
                f"{path}: Copier {kind} {mode:o}, ion-render {ion_render_kind} {ion_render_mode:o}"
            )
        elif content != ion_render_content:
            found.append(f"{path} differs:\n{content_diff(content, ion_render_content)}")
    return found


@pytest.mark.parametrize("case", RENDERED)
def test_ion_render_renders_like_copier(
    case: str, template_repo: TemplateRepo, tmp_path: Path
) -> None:
    answers, user_defaults = RENDERED[case], USER_DEFAULTS.get(case, {})
    render_with_copier(template_repo, tmp_path / "copier", answers, user_defaults)
    process = render_with_ion_render(template_repo, tmp_path / "ion-render", answers, user_defaults)

    assert process.returncode == 0, process.stdout + process.stderr
    by_copier = snapshot(tmp_path / "copier")
    found = differences(by_copier, snapshot(tmp_path / "ion-render"))
    assert not found, "\n".join(found)
    response = json.loads(process.stdout)
    recorded = yaml.safe_load((tmp_path / "copier/.copier-answers.yml").read_text())
    assert response["answers"] == {
        question: answer for question, answer in recorded.items() if not question.startswith("_")
    }
    # The contract sorts the paths as text: `src-tauri/` before `src/`, unlike `Path`s.
    assert response["files"] == sorted(
        path for path, entry in by_copier.items() if entry[0] == "file"
    )


@pytest.mark.parametrize("question", REFUSED)
def test_ion_render_refuses_what_copier_refuses(
    question: str, template_repo: TemplateRepo, tmp_path: Path
) -> None:
    with pytest.raises(ValueError, match=f"'{question}'"):
        render_with_copier(template_repo, tmp_path / "copier", REFUSED[question], {})
    process = render_with_ion_render(template_repo, tmp_path / "ion-render", REFUSED[question], {})

    assert process.returncode == 1
    error = json.loads(process.stdout)["error"]
    assert error["kind"] == "answers"
    assert list(error["questions"]) == [question]
    assert not (tmp_path / "ion-render").exists()
