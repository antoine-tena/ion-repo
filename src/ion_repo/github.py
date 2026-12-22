"""Creation of the GitHub repo, protection of main and develop, invitations of the team."""

import json
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from ion_score import ui

from ion_repo.shell import KilnError, run, step
from ion_repo.stack import is_production

LOGIN_URL = "https://github.com/login/device"
LOGIN_TIMEOUT = 5
INSTALL_GH = "https://cli.github.com"
# `owner/name` of a GitHub remote, ssh or https, with or without `.git`.
GITHUB_REPOSITORY = re.compile(r"github\.com[:/](?P<repository>[^/]+/[^/]+?)(?:\.git)?/?$")
# A private repo whose plan has no rulesets gets a 403 on the listing (message "Upgrade to GitHub
# Pro…", not seen on a real free account: the status is what is relied on, ion-repo#T-479).
PLAN_REFUSAL = ("HTTP 403", "Upgrade to GitHub")
# The workflow ion-repo generates; GitHub is asked a few times whether it lists it (ion-repo#T-168).
CI_WORKFLOW = ".github/workflows/ci.yml"
REGISTRATION_ATTEMPTS = 5
REGISTRATION_PAUSE = 2.0
MAIN_RULESET_NAME = "Protection main"
DEVELOP_RULESET_NAME = "Protection develop"
REPOSITORY_ADMIN_ROLE_ID = 5

# develop, the work and integration branch, can be neither deleted nor rewritten.
DEVELOP_RULESET = {
    "name": DEVELOP_RULESET_NAME,
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["refs/heads/develop"], "exclude": []}},
    "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}],
}


def main_ruleset(*, production: bool) -> dict[str, object]:
    """`Protection main`: nobody pushes to it. A repo that ships lets the admin move `main` (the
    release's merge); one with no production (ion-repo#T-480) lets nobody: no bypass, no force
    push."""
    rules: list[dict[str, str]] = [{"type": "deletion"}, {"type": "update"}]
    ruleset: dict[str, object] = {
        "name": MAIN_RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": []}},
    }
    if production:
        ruleset["bypass_actors"] = [
            {
                "actor_id": REPOSITORY_ADMIN_ROLE_ID,
                "actor_type": "RepositoryRole",
                "bypass_mode": "always",
            },
        ]
    else:
        rules.append({"type": "non_fast_forward"})
    ruleset["rules"] = rules
    return ruleset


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
    # `main` first and alone: the empty repo's default branch, its own push event. Both at once,
    # a new repo was left without its CI workflow registered (ion-repo#T-168, cause not proven).
    for branch in ("main", "develop"):
        run(["git", "push", "-q", "-u", "origin", branch], root)
    run(["gh", "repo", "edit", repository, "--default-branch", "develop"], root)
    step("GitHub: protection of main and develop")
    _post_ruleset(root, repository, main_ruleset(production=is_production(root)))
    _post_ruleset(root, repository, DEVELOP_RULESET)
    step("GitHub: security alerts and fixes (Dependabot)")
    _enable_security_updates(root, repository)
    owner = repository.split("/")[0]
    for login in team_logins:
        if login != owner:
            step(f"GitHub: inviting {login}")
            _gh_put(root, f"repos/{repository}/collaborators/{login}", "permission=push")
    _report_unregistered_ci(root, repository)


def _report_unregistered_ci(root: Path, repository: str) -> None:
    """Says so when GitHub still does not list the CI workflow just pushed: running it would
    answer 404. Silent when there is none, or GitHub cannot tell."""
    if not (root / CI_WORKFLOW).is_file():
        return
    command = ["gh", "api", f"repos/{repository}/actions/workflows", "--jq", ".workflows[].path"]
    for attempt in range(REGISTRATION_ATTEMPTS):
        if attempt:
            time.sleep(REGISTRATION_PAUSE)
        listed = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
        if listed.returncode != 0 or CI_WORKFLOW in listed.stdout.splitlines():
            return
    ui.note(
        f"GitHub has not registered {CI_WORKFLOW} yet: running it would answer 404. If it is "
        f"still missing from https://github.com/{repository}/actions, change that file on "
        "develop, commit and push."
    )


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
    protect_branches(root, repository)
    step("GitHub: security alerts and fixes (Dependabot)")
    _enable_security_updates(root, repository)


def protect_branches(root: Path, repository: str) -> None:
    """The rulesets of main and develop: the missing ones made, a drifted one put back in place."""
    step("GitHub: protection of main and develop")
    present = {found.name: found for found in list_rulesets(root, repository) or []}
    production = is_production(root)
    for ruleset in (main_ruleset(production=production), DEVELOP_RULESET):
        found = present.get(str(ruleset["name"]))
        if found is None:
            _post_ruleset(root, repository, ruleset)
        elif main_drifted(root, repository, found, production=production):
            step(f"GitHub: {found.name} brought back to what it should be")
            _put_ruleset(root, repository, found.id, ruleset)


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


@dataclass(frozen=True)
class Ruleset:
    id: int
    name: str
    enforcement: str


def list_rulesets(root: Path, repository: str) -> list[Ruleset] | None:
    """The repo's rulesets; None when GitHub could not say (gh, network, rights)."""
    listed = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{repository}/rulesets",
            "--jq",
            ".[] | [.id, .name, .enforcement] | @tsv",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode == 0:
        rows = (line.split("\t") for line in listed.stdout.splitlines() if line)
        return [Ruleset(int(row[0]), row[1], row[2]) for row in rows]
    if any(sign in listed.stdout + listed.stderr for sign in PLAN_REFUSAL):
        raise RulesetsNotOfferedError(f"{repository}: GitHub refuses to list the rulesets")
    return None


def missing_rulesets(rulesets: list[Ruleset]) -> list[str]:
    """The protection rulesets `ion repo publish` creates that the repo lacks."""
    present = {found.name for found in rulesets}
    return [name for name in (MAIN_RULESET_NAME, DEVELOP_RULESET_NAME) if name not in present]


def inactive_rulesets(rulesets: list[Ruleset]) -> list[str]:
    """Ours that exist but protect nothing (`disabled`, or `evaluate`: logged, not enforced)."""
    ours = (MAIN_RULESET_NAME, DEVELOP_RULESET_NAME)
    return [
        found.name for found in rulesets if found.name in ours and found.enforcement != "active"
    ]


def main_has_bypass(root: Path, repository: str, ruleset: Ruleset) -> bool | None:
    """Can someone push to `main` past its ruleset? None when GitHub could not say."""
    detail = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{repository}/rulesets/{ruleset.id}",
            "--jq",
            ".bypass_actors | length",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return int(detail.stdout.strip() or 0) > 0 if detail.returncode == 0 else None


def main_drifted(root: Path, repository: str, found: Ruleset, *, production: bool) -> bool:
    """A ruleset that exists but is not what `ion repo publish` would make: not active, or (main)
    a bypass that does not match `production`."""
    if found.enforcement != "active":
        return True
    if found.name != MAIN_RULESET_NAME:
        return False
    has_bypass = main_has_bypass(root, repository, found)
    return has_bypass is not None and has_bypass != production


def _put_ruleset(
    root: Path, repository: str, ruleset_id: int, ruleset: Mapping[str, object]
) -> None:
    completed = subprocess.run(
        [
            "gh",
            "api",
            "-X",
            "PUT",
            f"repos/{repository}/rulesets/{ruleset_id}",
            "--input",
            "-",
            "--silent",
        ],
        cwd=root,
        input=json.dumps(ruleset),
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise KilnError("GitHub refused to update the ruleset")


def main_commit_count(root: Path, repository: str) -> int | None:
    """1 or 2: whether `main` holds one commit or more (GitHub's page of 2 is enough to tell);
    None when GitHub could not say."""
    page = subprocess.run(
        ["gh", "api", f"repos/{repository}/commits?sha=main&per_page=2", "--jq", "length"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return int(page.stdout.strip() or 0) if page.returncode == 0 else None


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
