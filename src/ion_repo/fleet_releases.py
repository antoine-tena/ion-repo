"""`ion repo status --releases`: what each repo of the code folder has to release, and what
blocks it. Read from the refs already there: nothing is fetched."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from ion_score import ui
from ion_score.waivers import Waivers, load

from ion_repo import fleet, palette
from ion_repo.shell import KilnError, capture
from ion_repo.stack import answers_if_any
from ion_repo.versions import release_version

RELEASE_COLUMNS = (
    ("repo", 30),
    ("ahead", 7),
    ("tag", 12),
    ("license", 9),
    ("pypi", 16),
    ("deploy", 14),
)
NONE_SHOWN = "—"


@dataclass(frozen=True)
class ReleaseStatus:
    """Release readiness of one repo of the code folder."""

    ahead: int | None
    last_tag: str
    license: str
    pypi_name: str
    deployment: str
    blockers: tuple[str, ...]


def show_releases(code_dir: Path) -> None:
    """Lists every repo of the code folder with what it has to release and what blocks it."""
    header = " ".join(f"{title:<{width}}" for title, width in RELEASE_COLUMNS) + " blockers"
    print(" ", ui.paint(header.upper(), palette.TITLE, bold=True))
    roots = [repo.root for repo in fleet.find_repos(code_dir)] + fleet.find_adopted(code_dir)
    ready_count = 0
    blocked_count = 0
    with ThreadPoolExecutor(max_workers=32) as pool:
        for root, info in zip(roots, pool.map(release_status, roots), strict=True):
            if info.ahead:
                if info.blockers:
                    blocked_count += 1
                else:
                    ready_count += 1
            _print_release_status(code_dir, root, info)
    if ready_count or blocked_count:
        parts = []
        if ready_count:
            parts.append(ui.paint(f"{ready_count} ready to release", ui.MOSS))
        if blocked_count:
            parts.append(ui.paint(f"{blocked_count} ahead but blocked", ui.FIRE))
        print(f"\n  {', '.join(parts)}")


def release_status(root: Path) -> ReleaseStatus:
    """Computes commits ahead of `main`, last tag, license, `pypi_name`, deployment and blockers."""
    answers = answers_if_any(root)
    integration = fleet.integration_branch(root)
    refs = set(capture(["git", "for-each-ref", "--format=%(refname)"], root).splitlines())
    main_refs = _existing(refs, "main")
    license_name = _license_name(root, answers)
    return ReleaseStatus(
        ahead=_commits_ahead(root, main_refs, _existing(refs, integration) or ["HEAD"]),
        last_tag=_last_tag(root),
        license=license_name,
        pypi_name=str(answers.get("pypi_name") or ""),
        deployment=_deployment_summary(root, answers),
        blockers=tuple(
            _release_blockers(
                root,
                answers,
                has_main=bool(main_refs),
                is_dirty=bool(capture(["git", "status", "--porcelain"], root)),
                waivers=load(root),
                license_name=license_name,
            )
        ),
    )


def _existing(refs: set[str], branch: str) -> list[str]:
    """The branch here and on origin: either one may be behind the other."""
    wanted = (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}")
    return [ref for ref in wanted if ref in refs]


def _commits_ahead(root: Path, main_refs: list[str], targets: list[str]) -> int | None:
    """Commits of the integration branch, here or on origin, that neither `main` holds. None
    without `main`; 0 when a `main` already has the same files (the merge back of a release)."""
    if not main_refs:
        return None
    try:
        command = ["git", "rev-list", "--count", *targets, "--not", *main_refs]
        ahead = int(capture(command, root))
        if ahead and _trees(root, targets) <= _trees(root, main_refs):
            return 0
    except KilnError, ValueError:
        return None
    return ahead


def _trees(root: Path, refs: list[str]) -> set[str]:
    return set(capture(["git", "rev-parse", *(f"{ref}^{{tree}}" for ref in refs)], root).split())


def _last_tag(root: Path) -> str:
    """The highest release, a release over its candidates; otherwise the highest tag."""
    tags = capture(["git", "tag", "--sort=-v:refname"], root).splitlines()
    releases = [(version, tag) for tag in tags if (version := release_version(tag)) is not None]
    if releases:
        return max(releases)[1]
    return tags[0] if tags else NONE_SHOWN


def _license_name(root: Path, answers: dict[str, object]) -> str:
    configured = str(answers.get("license") or "")
    if configured:
        return configured
    if (root / "LICENSE").is_file() or (root / "LICENSE.md").is_file():
        return "LICENSE"
    if pair := sorted(path.name for path in root.glob("LICENSE-*")):
        return " + ".join(pair)
    return NONE_SHOWN


def _deployment_summary(root: Path, answers: dict[str, object]) -> str:
    if answers.get("production") is False:
        return "no prod"
    targets: list[str] = []
    if answers.get("deploy") == "vps" or (root / "scripts/ops/deploy-backend.sh").is_file():
        targets.append("vps")
    if (
        answers.get("frontend_deploy") == "vercel"
        or (root / "scripts/ops/deploy-frontend.sh").is_file()
    ):
        targets.append("vercel")
    if answers.get("pypi_publish") is True:
        targets.append("pypi")
    if answers.get("claude_plugin") is True:
        targets.append("plugin")
    return ", ".join(targets) if targets else NONE_SHOWN


def _release_blockers(
    root: Path,
    answers: dict[str, object],
    *,
    has_main: bool,
    is_dirty: bool,
    waivers: Waivers,
    license_name: str,
) -> list[str]:
    blockers: list[str] = []
    if answers.get("production") is False:
        blockers.append("production=false")
    if not has_main:
        blockers.append("no main")
    if is_dirty:
        blockers.append("dirty tree")
    if waivers.errors:
        blockers.append("expired waiver")
    if answers.get("pypi_publish") is True:
        if license_name == NONE_SHOWN:
            blockers.append("no license for PyPI")
        if not (root / ".github/workflows/pypi.yml").is_file():
            blockers.append("no pypi.yml")
    return blockers


def _print_release_status(code_dir: Path, root: Path, info: ReleaseStatus) -> None:
    if info.ahead is None:
        ahead_text, ahead_color = NONE_SHOWN, ui.STONE
    elif info.ahead == 0:
        ahead_text, ahead_color = "0", ui.STONE
    else:
        ahead_text = f"+{info.ahead}"
        ahead_color = ui.FIRE if info.blockers else ui.MOSS
    pypi_text = info.pypi_name or NONE_SHOWN
    blockers_text = ", ".join(info.blockers) if info.blockers else NONE_SHOWN
    print(
        " ",
        ui.paint(f"{root.relative_to(code_dir)!s:<30}", bold=True),
        ui.paint(f"{ahead_text:<7}", ahead_color),
        ui.paint(
            f"{info.last_tag:<12}",
            ui.STONE_LIGHT if info.last_tag != NONE_SHOWN else ui.STONE,
        ),
        ui.paint(f"{info.license:<9}", ui.STONE_LIGHT if info.license != NONE_SHOWN else ui.STONE),
        ui.paint(f"{pypi_text:<16}", ui.STONE_LIGHT if info.pypi_name else ui.STONE),
        ui.paint(f"{info.deployment:<14}", ui.STONE),
        ui.paint(blockers_text, ui.FIRE if info.blockers else ui.STONE),
    )
