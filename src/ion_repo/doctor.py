"""`ion repo doctor`: diagnosis of this machine and the current repo, with the command that fixes.

Three levels: ✓ fine, ! to look at (optional tool missing, repo behind), ✗ blocking (required
tool missing, gh logged out). The command fails while a blocking point remains. Nothing is
changed without `--fix` (`doctor_fix.py`): each fix is offered, never applied.
"""

import functools
import json
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path

from ion_score import ui

from ion_repo import doctor_fix, github, palette
from ion_repo.agents import uses_claude
from ion_repo.charter.config import charter_path
from ion_repo.config import (
    DEFAULT_STATUSLINE,
    UserConfig,
    config_path,
    detect_system,
    load_config,
)
from ion_repo.hook_runner import FALLBACK_RUNNER, hook_runner
from ion_repo.install import (
    BASE_PLUGIN,
    SYSTEM_HINTS,
    base_plugin_enabled,
    moved_from,
    pnpm_behind,
)
from ion_repo.shell import INSTALL_HINTS, KilnError
from ion_repo.stack import ANSWERS_FILE, Stack, is_production, load_stack, read_answers
from ion_repo.statusline import claude_settings_path, is_stale_statusline
from ion_repo.versions import installed_version, latest_release, release_version, upgrade_command

PROBE_TIMEOUT = 5
GITHUB_LOGIN_URL = "https://github.com/login/device"
LABEL_WIDTH = 16
PODMAN_RECOMMENDATION = "podman recommended: rootless, no daemon"

MORE_THAN_ONE = 2  # commits GitHub's page of two returns when main holds more than one


class Level(Enum):
    OK = "ok"
    WARN = "to look at"
    FAIL = "blocking"


@dataclass(frozen=True)
class Finding:
    level: Level
    label: str
    detail: str
    fix: str = ""
    # What `--fix` runs; None: the command is left to the user.
    remedy: Callable[[], None] | None = field(default=None, compare=False)


def run_doctor(cwd: Path, *, fix: bool = False) -> None:
    config = load_config()
    root = _repo_root(cwd)
    stack = _stack(root)
    sections = [("Machine", workstation_findings(config, stack))]
    if root is not None:
        sections.append((f"Repo {root.name}", repo_findings(root, stack)))
    for title, findings in sections:
        print(f"\n  {ui.paint(title.upper(), palette.TITLE, bold=True)}")
        for finding in findings:
            print_finding(finding)
    findings = [finding for _, section in sections for finding in section]
    blocking = sum(finding.level is Level.FAIL for finding in findings)
    warnings = sum(finding.level is Level.WARN for finding in findings)
    if fix:
        doctor_fix.apply_fixes(findings)
    if blocking:
        raise KilnError(f"{blocking} blocking point(s), {warnings} to look at")
    if warnings:
        print()
        ui.note(f"  Nothing blocking; {warnings} point(s) to look at.")
    else:
        ui.success("All is well.")


def print_finding(finding: Finding) -> None:
    if ui.is_styled():
        marks = {
            Level.OK: ui.paint("✓", ui.MOSS),
            Level.WARN: ui.paint("!", ui.FIRE, bold=True),
            Level.FAIL: ui.paint("✗", ui.EMBER, bold=True),
        }
        fix_prefix = "→ "
    else:
        marks = {
            Level.OK: "OK  ",
            Level.WARN: "WARN",
            Level.FAIL: "FAIL",
        }
        fix_prefix = "fix: "
    label = ui.paint(f"{finding.label:<{LABEL_WIDTH}}", ui.STONE_LIGHT, bold=True)
    detail = finding.detail if finding.level is Level.OK else ui.paint(finding.detail, ui.FIRE)
    print(f"    {marks[finding.level]} {label}{detail}")
    if finding.fix:
        print(f"      {' ' * LABEL_WIDTH}{ui.paint(fix_prefix + finding.fix, ui.STONE)}")


# --- Machine ---


def workstation_findings(config: UserConfig, stack: Stack | None) -> list[Finding]:
    system = config.system or detect_system()
    findings = [
        _tool("git", required=True, fix=INSTALL_HINTS["git"]),
        _tool("uv", required=True, fix=INSTALL_HINTS["uv"]),
        _github(),
        _tool(
            "pnpm",
            required=stack is not None and stack.pnpm_dir is not None,
            fix=SYSTEM_HINTS["pnpm"][system],
        ),
        _container_engine(
            required=stack is not None and stack.has_podman,
            fix=SYSTEM_HINTS["podman"][system],
        ),
        _tool(
            "java",
            required=stack is not None and stack.maven_dir is not None,
            fix=SYSTEM_HINTS["java"][system],
            version_command=["java", "-version"],
        ),
        _hook_runner(),
        _kiln_tool(),
        _config(config),
        # Nothing of Claude Code to install for who does not use it.
        *([_claude_plugin(), _statusline(config)] if uses_claude(config) else []),
    ]
    return findings


def _container_engine(*, required: bool, fix: str) -> Finding:
    """Podman first; Docker is accepted without failing, noting why podman is recommended."""
    if shutil.which("podman") is not None:
        return _tool("podman", required=required, fix=fix)
    if shutil.which("docker") is not None:
        finding = _tool("docker", required=False, fix=fix)
        if finding.level is Level.OK:
            return Finding(Level.OK, "docker", f"{finding.detail} ({PODMAN_RECOMMENDATION})")
        return Finding(finding.level, "docker", f"{finding.detail} ({PODMAN_RECOMMENDATION})", fix)
    level = Level.FAIL if required else Level.WARN
    reason = "required by this repo" if required else "missing (useful for some stacks)"
    return Finding(level, "podman", f"{reason} ({PODMAN_RECOMMENDATION})", fix)


def _tool(
    name: str,
    *,
    required: bool,
    fix: str,
    version_command: list[str] | None = None,
) -> Finding:
    level = Level.FAIL if required else Level.WARN
    if shutil.which(name) is None:
        needed = "required by this repo" if required else "missing (useful for some stacks)"
        return Finding(level, name, needed, fix)
    completed = _completed(version_command or [name, "--version"])
    output = (completed.stdout or completed.stderr).strip() if completed else ""
    first_line = output.splitlines()[0] if output else ""
    # A stub that only says the tool is missing, like macOS's /usr/bin/java without a JDK.
    if completed is not None and completed.returncode != 0:
        return Finding(level, name, f"not working: {first_line or 'no output'}", fix)
    return Finding(Level.OK, name, first_line or "present")


def _hook_runner() -> Finding:
    """Either prek or pre-commit runs the hooks; prek is the faster, so its absence is a hint."""
    runner = hook_runner()
    finding = _tool(runner, required=False, fix="ion repo install (in a repo)")
    if shutil.which(runner) is None:
        return replace(finding, remedy=doctor_fix.runner_remedy())
    if runner == FALLBACK_RUNNER and finding.level is Level.OK:
        return Finding(Level.OK, runner, f"{finding.detail} (prek is faster: ion repo install)")
    return finding


def _github() -> Finding:
    if shutil.which("gh") is None:
        hint = INSTALL_HINTS["gh"]
        return Finding(Level.WARN, "gh", "missing (ion repo new creates the GitHub repo)", hint)
    status = _completed(["gh", "auth", "status"])
    if status is None or status.returncode != 0:
        login = f"gh auth login (enter the code at {GITHUB_LOGIN_URL})"
        return Finding(Level.FAIL, "gh", "logged out", login)
    account = next(
        (
            line.split("account", 1)[1].split()[0]
            for line in (status.stdout + status.stderr).splitlines()
            if "Logged in to" in line and "account" in line
        ),
        "",
    )
    return Finding(Level.OK, "gh", f"logged in{f' ({account})' if account else ''}")


def _kiln_tool() -> Finding:
    current = installed_version()
    latest = _latest_release()
    if latest is None:
        return Finding(Level.OK, "ion-repo", f"{current} (no published release, or offline)")
    current_version, latest_version = release_version(current.split()[0]), release_version(latest)
    if (
        current_version is not None
        and latest_version is not None
        and current_version < latest_version
    ):
        upgrade = upgrade_command(latest)
        return Finding(
            Level.WARN,
            "ion-repo",
            f"{current}, {latest} available",
            upgrade,
            doctor_fix.upgrade_remedy(latest),
        )
    return Finding(Level.OK, "ion-repo", f"{current} (latest release: {latest})")


def _claude_plugin() -> Finding:
    if base_plugin_enabled():
        return Finding(Level.OK, "Claude plugin", f"{BASE_PLUGIN} enabled")
    return Finding(
        Level.WARN,
        "Claude plugin",
        f"{BASE_PLUGIN} not enabled on this machine",
        "ion repo install --machine",
        doctor_fix.plugin_remedy(),
    )


def _config(config: UserConfig) -> Finding:
    if config.system is None:
        return Finding(Level.WARN, "configuration", "system not recorded", "ion repo install")
    if not config.code_dir.is_dir():
        return Finding(
            Level.WARN,
            "configuration",
            f"code folder not found: {config.code_dir}",
            f'code_dir = "…" in {config_path()}',
        )
    return Finding(Level.OK, "configuration", f"{config.system}, repos in {config.code_dir}")


def _statusline(config: UserConfig) -> Finding:
    path = claude_settings_path()
    try:
        settings = json.loads(path.read_text()) if path.exists() else {}
    except ValueError:
        return Finding(Level.WARN, "status line", f"unreadable: {path}", f"fix the JSON in {path}")
    if is_stale_statusline(settings.get("statusLine")):
        fix = f"ion repo set statusline={config.statusline or DEFAULT_STATUSLINE}"
        return Finding(Level.WARN, "status line", "stale command in Claude Code's settings", fix)
    return Finding(Level.OK, "status line", "up to date")


# --- Current repo ---


def repo_findings(root: Path, stack: Stack | None) -> list[Finding]:
    findings = [_template(root), *rulesets_findings(root)]
    if stack is None:
        return findings
    findings.append(_hook(root))
    for directory in stack.python_dirs:
        findings.append(_venv(root / directory / ".venv", f"{directory} (uv)"))
    if stack.pnpm_dir is not None:
        findings.append(_pnpm(root / stack.pnpm_dir, f"{stack.pnpm_dir} (pnpm)"))
    if stack.has_api:
        env_file = root / stack.backend_dir / ".env"
        findings.append(
            Finding(Level.OK, "backend/.env", "present")
            if env_file.exists()
            else Finding(Level.FAIL, "backend/.env", "missing", "ion repo install")
        )
    return findings


def rulesets_findings(root: Path) -> list[Finding]:
    """The rulesets `ion repo publish` creates (main and develop): a WARN when one is missing, not
    enforced, or (a repo with no production) still lets someone push to main, and when main holds
    more than its initial commit. Nothing without gh, a login, a GitHub origin or an answer from
    GitHub (the `gh` finding and the network already say what they can)."""
    repository = github.origin_repository(root) if github.login() else None
    if repository is None:
        return []
    try:
        rulesets = github.list_rulesets(root, repository)
    except github.RulesetsNotOfferedError:
        detail = "GitHub refuses to list rulesets (plan without them, or no right to read them)"
        return [
            Finding(
                Level.WARN,
                "rulesets",
                detail,
                "if private on a free plan: make the repo public or upgrade",
            )
        ]
    if rulesets is None:
        return []
    findings = [_rulesets_finding(root, repository, rulesets)]
    if not is_production(root):
        findings.extend(_unshipped_main(root, repository))
    return findings


def _rulesets_finding(root: Path, repository: str, rulesets: list[github.Ruleset]) -> Finding:
    if missing := github.missing_rulesets(rulesets):
        return Finding(Level.WARN, "rulesets", f"missing: {', '.join(missing)}", "ion repo publish")
    if inactive := github.inactive_rulesets(rulesets):
        detail = f"not enforced: {', '.join(inactive)}"
        return Finding(Level.WARN, "rulesets", detail, "ion repo publish")
    if not is_production(root):
        main = next(found for found in rulesets if found.name == github.MAIN_RULESET_NAME)
        if github.main_has_bypass(root, repository, main):
            detail = "main still lets the admin push, and this repo has no production"
            return Finding(Level.WARN, "rulesets", detail, "ion repo publish")
    return Finding(Level.OK, "rulesets", "main and develop protected")


def _unshipped_main(root: Path, repository: str) -> list[Finding]:
    """No production: `main` is the initial commit and the work is on develop."""
    if github.main_commit_count(root, repository) == MORE_THAN_ONE:
        detail = "main holds more than its initial commit: the work belongs on develop"
        return [Finding(Level.WARN, "main", detail, "move those commits to develop, reset main")]
    return []


def _template(root: Path) -> Finding:
    if not (root / ANSWERS_FILE).exists():
        if _is_kiln_source(root):
            return Finding(Level.OK, "template", "kiln's own repo (the template's source)")
        if charter_path(root) is not None:
            return Finding(Level.OK, "template", "adopted repo (charter without template)")
        return Finding(
            Level.WARN, "template", "not an ion-repo repo", "ion repo new, or ion repo adopt"
        )
    commit = str(read_answers(root).get("_commit", "?"))
    latest = _latest_release()
    current_version = release_version(commit)
    latest_version = release_version(latest or "")
    if latest_version is None:
        return Finding(Level.OK, "template", commit)
    if current_version is None or current_version < latest_version:
        return Finding(
            Level.WARN,
            "template",
            f"{commit}, {latest} available",
            "ion repo update, on a branch (skill /repo:update)",
        )
    return Finding(Level.OK, "template", f"{commit} (up to date)")


def _is_kiln_source(root: Path) -> bool:
    """kiln's checkout renders the template rather than being rendered by it."""
    pyproject = root / "pyproject.toml"
    return (
        (root / "copier.yml").is_file()
        and (root / "template").is_dir()
        and pyproject.is_file()
        and 'name = "ion-repo"' in pyproject.read_text(encoding="utf-8")
    )


def _hook(root: Path) -> Finding:
    hooks_dir = _completed(["git", "rev-parse", "--git-path", "hooks"], cwd=root)
    path = root / (hooks_dir.stdout.strip() if hooks_dir else ".git/hooks") / "pre-commit"
    if path.exists():
        return Finding(Level.OK, "pre-commit", "hook installed")
    if not (root / ".pre-commit-config.yaml").exists():
        # ion repo install has nothing to install: the config comes with the template.
        return Finding(Level.WARN, "pre-commit", "no .pre-commit-config.yaml", "ion repo adopt")
    return Finding(
        Level.WARN,
        "pre-commit",
        "hook missing",
        "ion repo install",
        doctor_fix.hooks_remedy(root),
    )


def _venv(venv: Path, label: str) -> Finding:
    created_in = moved_from(venv)
    if created_in is None:
        return _installed(venv, label, "uv sync")
    return Finding(
        Level.FAIL, label, f"venv created in {created_in}: its tools fail", "ion repo install"
    )


def _pnpm(directory: Path, label: str) -> Finding:
    modules = directory / "node_modules"
    if modules.is_dir() and pnpm_behind(directory):
        return Finding(Level.WARN, label, "older than pnpm-lock.yaml", "pnpm install")
    return _installed(modules, label, "pnpm install")


def _installed(path: Path, label: str, fix: str) -> Finding:
    if path.exists():
        return Finding(Level.OK, label, "dependencies installed")
    return Finding(Level.WARN, label, "dependencies missing", f"ion repo install (or {fix})")


# --- Tools ---


def _completed(
    command: list[str], cwd: Path | None = None
) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=PROBE_TIMEOUT, check=False
        )
    except subprocess.TimeoutExpired, OSError:
        return None


def _repo_root(cwd: Path) -> Path | None:
    completed = _completed(["git", "rev-parse", "--show-toplevel"], cwd=cwd)
    if completed is None or completed.returncode != 0:
        return None
    return Path(completed.stdout.strip())


@functools.cache
def _latest_release() -> str | None:
    """A single query to GitHub per diagnosis."""
    return latest_release()


def _stack(root: Path | None) -> Stack | None:
    if root is None:
        return None
    try:
        return load_stack(root)
    except KilnError, OSError, ValueError:
        return None
