"""Creation of the GitHub repo, protection of main and develop, invitations of the team."""

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from ion_score import ui

from ion_repo.shell import KilnError, run, step

LOGIN_URL = "https://github.com/login/device"
LOGIN_TIMEOUT = 5
INSTALL_GH = "https://cli.github.com"
# `owner/name` of a GitHub remote, ssh or https, with or without `.git`.
GITHUB_REPOSITORY = re.compile(r"github\.com[:/](?P<repository>[^/]+/[^/]+?)(?:\.git)?/?$")
# A private repo whose plan has no rulesets gets a 403 on the listing (message "Upgrade to GitHub
# Pro…", not seen on a real free account: the status is what is relied on, ion-repo#T-479).
PLAN_REFUSAL = ("HTTP 403", "Upgrade to GitHub")
MAIN_RULESET_NAME = "Protection main"
DEVELOP_RULESET_NAME = "Protection develop"
REPOSITORY_ADMIN_ROLE_ID = 5

# main keeps the single initial commit: locked, nobody pushes to it, except the admin who may
# rewrite it. develop, the work and integration branch, can be neither deleted nor rewritten.
DEVELOP_RULESET = {
    "name": DEVELOP_RULESET_NAME,
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["refs/heads/develop"], "exclude": []}},
    "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}],
}
MAIN_RULESET = {
    "name": MAIN_RULESET_NAME,
    "target": "branch",
    "enforcement": "active",
    "conditions": {
        "ref_name": {"include": ["refs/heads/main"], "exclude": []},
    },
    "bypass_actors": [
        {
            "actor_id": REPOSITORY_ADMIN_ROLE_ID,
            "actor_type": "RepositoryRole",
            "bypass_mode": "always",
        },
    ],
    "rules": [{"type": "deletion"}, {"type": "update"}],
}


def login() -> str | None:
    """GitHub account logged in to gh; None without gh, login or network."""
    if shutil.which("gh") is None:
        return None
    try:
        found = subprocess.run(
            ["gh", "api", "user", "--jq", ".login"],
            capture_output=True,
            text=True,
            timeout=LOGIN_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired, OSError:
        return None
    if found.returncode != 0:
        return None
    return found.stdout.strip() or None


def can_publish() -> bool:
    """Can GitHub be reached to create the repo? Without gh, or outside a terminal without a
    login, ion-repo goes without and says so (`ion repo publish` will do it later); in a terminal,
    the login is offered."""
    if shutil.which("gh") is None:
        ui.note(f"GitHub: no gh, repo not created. Later: {INSTALL_GH}, then ion repo publish.")
        return False
    if _is_logged_in():
        return True
    if not sys.stdin.isatty():
        ui.note("GitHub: gh is not logged in, repo not created. Later: ion repo publish.")
        return False
    ensure_logged_in()
    return True


def ensure_logged_in() -> None:
    """Checks gh's login before generating anything; in a terminal, offers it."""
    if _is_logged_in():
        return
    if not sys.stdin.isatty():
        raise KilnError(
            f"gh is not logged in to GitHub: run `gh auth login --web` ({LOGIN_URL}), "
            "or `ion repo new … --no-github`"
        )
    step(f"GitHub: login (open {LOGIN_URL} and enter the code shown)")
    run(["gh", "auth", "login", "--web", "--git-protocol", "https"], Path.cwd(), live=True)
    if not _is_logged_in():
        raise KilnError(f"GitHub login did not complete: try again at {LOGIN_URL}")


def _is_logged_in() -> bool:
    status = subprocess.run(["gh", "auth", "status"], capture_output=True, check=False)
    return status.returncode == 0


def publish(root: Path, repository: str, team_logins: list[str]) -> None:
    step(f"GitHub: private repo {repository}")
    run(["gh", "repo", "create", repository, "--private", "--source", "."], root)
    run(["git", "push", "-q", "-u", "origin", "main", "develop"], root)
    run(["gh", "repo", "edit", repository, "--default-branch", "develop"], root)
    step("GitHub: protection of main and develop")
    _post_ruleset(root, repository, MAIN_RULESET)
    _post_ruleset(root, repository, DEVELOP_RULESET)
    step("GitHub: security alerts and fixes (Dependabot)")
    _enable_security_updates(root, repository)
    owner = repository.split("/")[0]
    for login in team_logins:
        if login != owner:
            step(f"GitHub: inviting {login}")
            _gh_put(root, f"repos/{repository}/collaborators/{login}", "permission=push")


def protect_existing(root: Path, repository: str) -> None:
    """A repo already on GitHub (adopted, made without ion-repo): develop made from main where it
    is missing, made the default branch, the rulesets it lacks, Dependabot's security fixes."""
    has_develop = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", "refs/heads/develop"],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if has_develop.returncode != 0:
        step("develop made from main")
        run(["git", "branch", "develop", "main"], root)
    run(["git", "push", "-q", "-u", "origin", "develop"], root)
    run(["gh", "repo", "edit", repository, "--default-branch", "develop"], root)
    step("GitHub: protection of main and develop")
    present = ruleset_names(root, repository) or set()
    for ruleset in (MAIN_RULESET, DEVELOP_RULESET):
        if ruleset["name"] not in present:
            _post_ruleset(root, repository, ruleset)
    step("GitHub: security alerts and fixes (Dependabot)")
    _enable_security_updates(root, repository)


class RulesetsNotOfferedError(KilnError):
    """The repo's GitHub plan does not offer rulesets: they would not protect anything."""


def origin_repository(root: Path) -> str | None:
    """`owner/name` of origin when it is on GitHub, else None."""
    remote = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    found = GITHUB_REPOSITORY.search(remote.stdout.strip()) if remote.returncode == 0 else None
    return found["repository"] if found else None


def ruleset_names(root: Path, repository: str) -> set[str] | None:
    """Names of the repo's rulesets; None when GitHub could not say (gh, network, rights)."""
    listed = subprocess.run(
        ["gh", "api", f"repos/{repository}/rulesets", "--jq", ".[].name"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode == 0:
        return set(listed.stdout.splitlines())
    if any(sign in listed.stdout + listed.stderr for sign in PLAN_REFUSAL):
        raise RulesetsNotOfferedError(f"{repository}: GitHub does not offer rulesets on this plan")
    return None


def missing_rulesets(root: Path, repository: str) -> list[str] | None:
    """The protection rulesets `ion repo publish` creates that the repo lacks; None = unknown."""
    present = ruleset_names(root, repository)
    if present is None:
        return None
    names = (MAIN_RULESET_NAME, DEVELOP_RULESET_NAME)
    return [name for name in names if name not in present]


def _gh_put(root: Path, endpoint: str, *fields: str) -> None:
    field_options = [option for field in fields for option in ("-f", field)]
    run(["gh", "api", "-X", "PUT", endpoint, *field_options, "--silent"], root)


def _enable_security_updates(root: Path, repository: str) -> None:
    """Dependabot only offers security fixes; the rest goes through ion repo update."""
    _gh_put(root, f"repos/{repository}/vulnerability-alerts")
    _gh_put(root, f"repos/{repository}/automated-security-fixes")


def _post_ruleset(root: Path, repository: str, ruleset: Mapping[str, object]) -> None:
    completed = subprocess.run(
        ["gh", "api", "-X", "POST", f"repos/{repository}/rulesets", "--input", "-", "--silent"],
        cwd=root,
        input=json.dumps(ruleset),
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise KilnError("GitHub refused to create the ruleset")
