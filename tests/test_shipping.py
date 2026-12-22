"""`ion repo version cut` and `ion repo version promote` on a throwaway repo with its own origin
(ion-repo#T-29)."""

import datetime
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from ion_score.model import load_rules
from packaging.version import Version

from ion_repo import github_ci, quality_sheet, release, shipping
from ion_repo.config import UserConfig
from ion_repo.release import Evidence, Tag, read_tags
from ion_repo.shell import KilnError

CHANGELOG = "# What's new\n\nHeader.\n\n## v0.1.0 — 2026-10-01\n- First release.\n"
_REAL_REQUIRE_PUBLIC_REHEARSAL = shipping._require_public_rehearsal


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(repo: Path, message: str) -> None:
    (repo / "notes.txt").write_text(message)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(shipping, "LOCK", ["true"])
    monkeypatch.setattr(shipping, "CHECKS", (["true"],))
    monkeypatch.setattr(shipping, "_require_public_rehearsal", lambda *_: None)
    # GitHub's CI, green unless a test says otherwise.
    monkeypatch.setattr(github_ci, "wait_until_green", lambda *_: "https://ci")
    monkeypatch.setattr(github_ci, "verdict", lambda *_: "success")
    origin, clone = tmp_path / "origin.git", tmp_path / "kiln"
    git(tmp_path, "init", "-q", "--bare", "-b", "develop", str(origin))
    git(tmp_path, "clone", "-q", str(origin), str(clone))
    (clone / "src/ion_repo").mkdir(parents=True)
    (clone / "src/ion_repo/versions.py").write_text("")
    (clone / "pyproject.toml").write_text('[project]\nname = "kiln-cli"\nversion = "0.1.0"\n')
    (clone / "CHANGELOG.md").write_text(CHANGELOG)
    for readme in shipping.READMES:
        (clone / readme).parent.mkdir(parents=True, exist_ok=True)
        (clone / readme).write_text("# ion-repo\n")
    (clone / "plugins/repo/.claude-plugin").mkdir(parents=True)
    (clone / "plugins/repo/.claude-plugin/plugin.json").write_text('{"version": "0.2.0"}\n')
    (clone / ".gitignore").write_text(".claude/\n")
    git(clone, "add", "-A")
    git(clone, "commit", "-qm", "chore: start")
    git(clone, "tag", "-a", "v0.1.0", "-m", "v0.1.0")
    git(clone, "branch", "main")
    git(clone, "push", "-q", "origin", "develop", "main", "v0.1.0")
    return clone


def publish(repo: Path, message: str) -> None:
    commit(repo, message)
    git(repo, "push", "-q", "origin", "develop")


def rewrite_draft(tree: Path, *, readmes: bool = True) -> None:
    changelog = tree / "CHANGELOG.md"
    changelog.write_text(changelog.read_text().replace(shipping.DRAFT_MARKER + "\n", ""))
    if readmes:
        for readme, _ in shipping.DOCS_BY_LANGUAGE:
            (tree / readme).write_text((tree / readme).read_text() + "What's new.\n")
    git(tree, "commit", "-qam", "docs(changelog): the entry rewritten")


def test_draft_puts_breaking_changes_first_and_leaves_chores_out() -> None:
    subjects = ["fix: a bug", "docs: typo", "feat!: renamed set", "feat: x\n\nBREAKING CHANGE: y"]

    entry = shipping.draft_entry("0.4.0", subjects, today="2026-10-19")

    assert entry.splitlines() == [
        "## v0.4.0 — 2026-10-19",
        shipping.DRAFT_MARKER,
        "- **Breaking**: Renamed set",
        "- **Breaking**: X",
        "- A bug",
    ]


def test_changelog_entry_is_the_body_of_its_version() -> None:
    changelog = CHANGELOG + "\n## v0.0.9 — 2026-09-01\n- Older.\n"

    assert shipping.changelog_entry(changelog, "0.1.0") == "- First release."
    with pytest.raises(KilnError):
        shipping.changelog_entry(changelog, "9.9.9")


def test_merge_message_skips_the_entry_markers() -> None:
    entry = "<!-- readme: unchanged: two fixes -->\n- `kiln` says it once.\n- Formula."

    assert shipping.merge_message("v0.4.12", entry) == "Version v0.4.12: `kiln` says it once."
    assert shipping.merge_message("v0.4.12", "<!-- readme: unchanged: why -->") == "Version v0.4.12"
    assert shipping.merge_message("v0.4.12", "") == "Version v0.4.12"


def test_cut_drafts_then_tags_a_candidate_once_the_entry_is_rewritten(repo: Path) -> None:
    (repo / "plugins/repo/hook.py").write_text("")
    publish(repo, "feat: ion repo version cut")

    shipping.cut(repo)
    tree = repo / ".claude/worktrees/release-v0.1.1"
    assert '"0.1.1"' in (tree / "pyproject.toml").read_text()
    assert '"0.2.1"' in (tree / "plugins/repo/.claude-plugin/plugin.json").read_text()
    entry = (tree / "CHANGELOG.md").read_text()
    assert entry.index("## v0.1.1") < entry.index("## v0.1.0")
    assert "- Ion repo version cut" in entry
    sheet = quality_sheet.scored_rules_of(shipping.changelog_entry(entry, "0.1.1").splitlines())
    assert sheet == sum(rule.is_scored for rule in load_rules())
    assert "not measured yet" in entry

    with pytest.raises(KilnError, match="still a draft"):
        shipping.cut(repo)
    rewrite_draft(tree)
    shipping.cut(repo)

    assert "v0.1.1-rc.1" in git(repo, "ls-remote", "--tags", "origin")


def test_promote_waits_for_the_soak_and_a_repo_then_publishes(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(repo, "feat: one")
    shipping.cut(repo)
    rewrite_draft(repo / ".claude/worktrees/release-v0.1.1")
    shipping.cut(repo)
    with pytest.raises(KilnError, match="no candidate ready"):
        shipping.promote(repo)  # tagged a moment ago: still soaking
    monkeypatch.setattr(release, "SOAK", datetime.timedelta(0))
    with pytest.raises(KilnError, match="no candidate ready"):
        shipping.promote(repo)  # soaked, but no repo of the machine runs it

    publish(repo, "fix: two")
    shipping.cut(repo)  # the open release is a candidate already: the next one starts
    # The candidate still open comes into the next release: its entry and number first.
    next_tree = repo / ".claude/worktrees/release-v0.1.2"
    assert git(next_tree, "merge-base", "--is-ancestor", "v0.1.1-rc.1", "HEAD") == ""
    changelog = (next_tree / "CHANGELOG.md").read_text()
    assert (
        changelog.index("## v0.1.2") < changelog.index("## v0.1.1") < changelog.index("## v0.1.0")
    )
    rewrite_draft(repo / ".claude/worktrees/release-v0.1.2")
    shipping.cut(repo)
    monkeypatch.setattr(shipping, "_adoption", lambda: {"v0.1.1-rc.1": ["club"]})
    shipping.promote(repo)

    git(repo, "fetch", "-q", "origin")
    assert git(repo, "rev-list", "-n1", "v0.1.1") == git(repo, "rev-list", "-n1", "v0.1.1-rc.1")
    assert git(repo, "merge-base", "--is-ancestor", "v0.1.1", "origin/main") == ""
    assert git(repo, "merge-base", "--is-ancestor", "v0.1.1", "origin/develop") == ""
    assert "release/v0.1.1" not in git(repo, "branch", "-a")
    assert [tag.name for tag in read_tags(repo)][-1] == "v0.1.2-rc.1"


def test_promote_from_the_release_worktree_removes_it_and_its_branch(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(repo, "feat: one")
    shipping.cut(repo)
    tree = repo / ".claude/worktrees/release-v0.1.1"
    rewrite_draft(tree)
    shipping.cut(repo)
    monkeypatch.setattr(release, "SOAK", datetime.timedelta(0))
    monkeypatch.setattr(shipping, "_adoption", lambda: {"v0.1.1-rc.1": ["club"]})
    monkeypatch.chdir(tree)  # where `/repo:release` and `cut` leave you

    shipping.promote(tree)

    assert not tree.exists()
    assert "release/v0.1.1" not in git(repo, "branch", "-a")
    assert "release/v0.1.1" not in git(repo, "ls-remote", "--heads", "origin")


def test_promote_refuses_a_candidate_not_ready() -> None:
    now = datetime.datetime.now(datetime.UTC)
    tags = [Tag("v0.1.1-rc.1", Version("0.1.1rc1"), now - datetime.timedelta(days=2))]

    with pytest.raises(KilnError, match="no repo runs it"):
        shipping.pick_candidate(tags, "v0.1.1", lambda _: Evidence("success"))
    with pytest.raises(KilnError, match=r"CI not green \(failure\)"):
        shipping.pick_candidate(tags, "v0.1.1", lambda _: Evidence("failure", ("club",)))
    with pytest.raises(KilnError, match="no candidate ready"):
        shipping.pick_candidate(tags, None, lambda _: Evidence("running", ("club",)))
    assert shipping.pick_candidate(tags, None, lambda _: Evidence("success", ("club",))) == tags[0]


def test_cut_tags_nothing_while_the_ci_of_the_release_is_red(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(repo, "feat: one")
    shipping.cut(repo)
    rewrite_draft(repo / ".claude/worktrees/release-v0.1.1")

    def red(*_: object) -> str:
        raise KilnError("the CI of release/v0.1.1 is not green (failure)")

    monkeypatch.setattr(github_ci, "wait_until_green", red)
    with pytest.raises(KilnError, match="not green"):
        shipping.cut(repo)

    remote = git(repo, "ls-remote", "origin")
    assert "refs/heads/release/v0.1.1" in remote  # pushed, for GitHub to check it
    assert "v0.1.1-rc.1" not in remote and "v0.1.1-rc.1" not in git(repo, "tag")


def test_draft_carries_what_repos_must_do_after_updating() -> None:
    subjects = ["feat: owner reserved\n\nAfter updating: give each owner's @login", "docs: typo"]

    entry = shipping.draft_entry("0.4.0", subjects, today="2026-10-19")

    assert entry.splitlines()[-2:] == [
        "- Owner reserved",
        "- **After updating**: give each owner's @login",
    ]


def test_a_fix_of_a_candidate_bumps_the_plugins_it_touches(repo: Path) -> None:
    publish(repo, "feat: one")
    shipping.cut(repo)
    tree = repo / ".claude/worktrees/release-v0.1.1"
    rewrite_draft(tree)
    shipping.cut(repo)
    manifest = tree / "plugins/repo/.claude-plugin/plugin.json"
    tagged = manifest.read_text()

    (tree / "plugins/repo/hook.py").write_text("fixed\n")
    git(tree, "add", "-A")
    git(tree, "commit", "-qm", "fix: the hook")
    shipping.cut(repo)

    assert "v0.1.1-rc.2" in git(repo, "ls-remote", "--tags", "origin")
    assert manifest.read_text() != tagged
    assert git(tree, "log", "-1", "--format=%s", "v0.1.1-rc.2") == (
        "chore(release): plugins of the fix bumped"
    )


def test_a_release_whose_readmes_say_nothing_new_is_not_tagged(repo: Path) -> None:
    publish(repo, "feat: one")
    shipping.cut(repo)
    tree = repo / ".claude/worktrees/release-v0.1.1"
    rewrite_draft(tree, readmes=False)

    with pytest.raises(
        KilnError,
        match=r"neither README\.md nor docs/reference\.md changed since v0\.1\.0",
    ):
        shipping.cut(repo)
    assert "v0.1.1-rc.1" not in git(repo, "tag")

    # Nothing visible to say: the entry says why, and the release goes.
    changelog = tree / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text()
        .replace("## v0.1.1 — ", "## v0.1.1 — ", 1)
        .replace("- One\n", "- One\n<!-- readme: unchanged, internal only -->\n", 1)
    )
    git(tree, "commit", "-qam", "docs(changelog): nothing for the README")
    shipping.cut(repo)
    assert "v0.1.1-rc.1" in git(repo, "tag")


def test_a_cut_stopped_by_a_conflict_drafts_before_it_tags(repo: Path) -> None:
    publish(repo, "feat: first")
    shipping.cut(repo)
    rewrite_draft(repo / ".claude/worktrees/release-v0.1.1")
    shipping.cut(repo)
    publish(repo, "feat: second")
    # The state a conflict carrying release/v0.1.1 leaves: the branch, resolved by hand, and
    # neither the draft nor the numbers.
    tree = repo / ".claude/worktrees/release-v0.1.2"
    git(repo, "worktree", "add", "-q", "-b", "release/v0.1.2", str(tree), "origin/develop")
    git(tree, "merge", "-q", "--no-ff", "origin/release/v0.1.1", "-m", "Merge release/v0.1.1")

    shipping.cut(repo)

    assert "v0.1.2-rc.1" not in git(repo, "ls-remote", "--tags", "origin")
    assert shipping.DRAFT_MARKER in (tree / "CHANGELOG.md").read_text()
    assert '"0.1.2"' in (tree / "pyproject.toml").read_text()
    rewrite_draft(tree)
    shipping.cut(repo)
    assert "v0.1.2-rc.1" in git(repo, "ls-remote", "--tags", "origin")


@pytest.mark.parametrize("command", [shipping.cut, shipping.promote])
def test_version_refuses_without_production(repo: Path, command: Callable[[Path], None]) -> None:
    """ion-repo#T-480: no production, no release; nothing tagged, no branch made."""
    (repo / ".copier-answers.yml").write_text("production: false\n")
    tags, branches = git(repo, "tag"), git(repo, "branch", "--list")

    with pytest.raises(KilnError, match="no production: this repo has no release"):
        command(repo)

    assert git(repo, "tag") == tags
    assert git(repo, "branch", "--list") == branches


def test_cut_stops_before_long_checks_when_rehearsal_is_private(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(repo, "feat: one")
    shipping.cut(repo)
    tree = repo / ".claude/worktrees/release-v0.1.1"
    rewrite_draft(tree)
    ran_checks = []
    monkeypatch.setattr(shipping, "_require_public_rehearsal", _REAL_REQUIRE_PUBLIC_REHEARSAL)
    monkeypatch.setattr(shipping, "REHEARSAL_URL", str(tmp_path / "missing.git"))
    monkeypatch.setattr(shipping, "CHECKS", (["sh", "-c", "touch ran_check"],))
    monkeypatch.setattr(shipping, "_redraw_images", lambda *_: ran_checks.append("images"))

    with pytest.raises(
        KilnError,
        match=r"gh repo edit antoine-tena/ion-repo-rehearsal --visibility public",
    ):
        shipping.cut(repo)

    assert not ran_checks
    assert not (tree / "ran_check").exists()
    assert "v0.1.1-rc.1" not in git(repo, "ls-remote", "--tags", "origin")


def test_require_public_rehearsal_accepts_a_clonable_repo(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shipping, "REHEARSAL_URL", str(tmp_path / "origin.git"))

    shipping._require_public_rehearsal(repo)


def test_reference_repo_line_and_previous_score() -> None:
    changelog = (
        "# What's new\n\n"
        "## v0.2.0 — 2026-10-20\n- New.\n"
        "- Reference repo: 58 → 61, and 74 with `ion repo fix`.\n\n"
        "## v0.1.0 — 2026-10-01\n- First.\n"
        "- Reference repo: 58, and 70 with `ion repo fix`.\n"
    )

    assert shipping.previous_reference_score(changelog) == 61
    assert shipping.format_reference_line(61, 74, 58) == (
        "- Reference repo: 58 → 61, and 74 with `ion repo fix`."
    )
    assert shipping.format_reference_line(58, 70) == (
        "- Reference repo: 58, and 70 with `ion repo fix`."
    )


def test_cut_writes_reference_repo_score_in_release_entry(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ref = tmp_path / "ref"
    ref.mkdir()
    monkeypatch.setattr(shipping, "load_config", lambda: UserConfig(reference_repo=ref))
    monkeypatch.setattr(shipping, "_measure_reference_repo", lambda *_: (61, 74))
    publish(repo, "feat: one")

    shipping.cut(repo)
    tree = repo / ".claude/worktrees/release-v0.1.1"
    entry = shipping.changelog_entry((tree / "CHANGELOG.md").read_text(), "0.1.1")
    assert "- Reference repo: 61, and 74 with `ion repo fix`." in entry

    # A second release compares against the previous entry's score.
    rewrite_draft(tree)
    shipping.cut(repo)
    monkeypatch.setattr(shipping, "_measure_reference_repo", lambda *_: (65, 78))
    publish(repo, "feat: two")
    shipping.cut(repo)
    next_tree = repo / ".claude/worktrees/release-v0.1.2"
    next_entry = shipping.changelog_entry((next_tree / "CHANGELOG.md").read_text(), "0.1.2")
    assert "- Reference repo: 61 → 65, and 78 with `ion repo fix`." in next_entry


def test_cut_stops_candidate_on_reference_score_drop_until_explained(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ref = tmp_path / "ref"
    ref.mkdir()
    monkeypatch.setattr(shipping, "load_config", lambda: UserConfig(reference_repo=ref))
    monkeypatch.setattr(shipping, "_measure_reference_repo", lambda *_: (58, 74))
    (repo / "CHANGELOG.md").write_text(
        "# What's new\n\n## v0.1.0 — 2026-10-01\n- First release.\n"
        "- Reference repo: 61, and 70 with `ion repo fix`.\n"
    )
    git(repo, "commit", "-qam", "docs: baseline reference score")
    publish(repo, "feat: one")

    shipping.cut(repo)
    tree = repo / ".claude/worktrees/release-v0.1.1"
    rewrite_draft(tree)

    with pytest.raises(KilnError, match=r"reference repo score dropped \(61 → 58\)"):
        shipping.cut(repo)
    assert "v0.1.1-rc.1" not in git(repo, "tag")

    changelog = tree / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text().replace(
            "- Reference repo: 61 → 58, and 74 with `ion repo fix`.",
            "- Reference repo: 61 → 58, and 74 with `ion repo fix`.\n"
            "<!-- reference-drop: new strict rule added -->",
        )
    )
    git(tree, "commit", "-qam", "docs(changelog): explain reference score drop")
    shipping.cut(repo)
    assert "v0.1.1-rc.1" in git(repo, "tag")


def test_measure_reference_repo_runs_read_only_and_fixes_local_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real git, the real `capture` and `run` signatures: only ion-repo's commands are played."""
    ref = tmp_path / "ref"
    ref.mkdir()
    git(ref, "init", "-q")
    git(ref, "remote", "add", "origin", "https://example.org/ref.git")
    git(ref, "commit", "-q", "--allow-empty", "-m", "chore: start")
    real_capture, real_run = shipping.capture, shipping.run
    scored: list[tuple[Path, str]] = []

    def play_capture(command: list[str], cwd: Path) -> str:
        if command[:4] != ["uv", "run", "ion-repo", "score"]:
            return real_capture(command, cwd)
        target = Path(command[-1])
        scored.append((target, git(target, "remote", "get-url", "origin")))
        fixed = git(target, "branch", "--show-current").startswith("ion-repo/fix-")
        return '{"score": 74}' if fixed else '{"score": 58}'

    def play_run(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
        if command[:4] == ["uv", "run", "ion-repo", "fix"]:
            git(Path(command[-1]), "branch", "ion-repo/fix-2026-10-17")
            return
        real_run(command, cwd, env)

    monkeypatch.setattr(shipping, "capture", play_capture)
    monkeypatch.setattr(shipping, "run", play_run)
    monkeypatch.setattr(shipping, "REFERENCE_COPIES", tmp_path / "cache")

    assert shipping._measure_reference_repo(tmp_path, ref) == (58, 74)

    (measured, url), (copy, copy_url) = scored
    assert measured == ref
    assert copy.parent.parent == tmp_path / "cache"
    assert url == copy_url
    assert not copy.exists()
    assert "ion-repo/fix" not in git(ref, "branch")


def test_measure_reference_repo_fails_when_path_is_missing(tmp_path: Path) -> None:
    with pytest.raises(KilnError, match="reference_repo not found"):
        shipping._measure_reference_repo(tmp_path, tmp_path / "missing")


PROMISE = (
    "## v1.0.0\n- What is public API: the commands and the grid format.\n"
    "- A major is supported for twelve months.\n\n"
)


def test_stable_proposes_one_from_any_0x_and_nothing_past_it() -> None:
    assert release.next_version(Version("0.4.17"), ["fix: a"], stable=True) == "1.0.0"
    with pytest.raises(KilnError, match="past it"):
        release.next_version(Version("1.2.0"), ["fix: a"], stable=True)


def test_stable_is_refused_without_the_note_stating_the_promise(repo: Path) -> None:
    publish(repo, "feat: one")
    with pytest.raises(KilnError, match="public API, the grid format, how long"):
        shipping.cut(repo, stable=True)
    (repo / "CHANGELOG.md").write_text(
        CHANGELOG.replace("## v0.1.0", "## v1.0.0\n- public API.\n\n## v0.1.0")
    )
    publish(repo, "docs: half a promise")
    with pytest.raises(KilnError, match="missing the grid format, how long"):
        release.show_release_status(repo, stable=True)
    assert "release/v" not in git(repo, "branch", "-a")


def test_cut_stable_drafts_1_0_0_with_the_promise_first(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "CHANGELOG.md").write_text(CHANGELOG.replace("## v0.1.0", PROMISE + "## v0.1.0"))
    publish(repo, "feat: the last of 0.x")

    release.show_release_status(repo, stable=True)
    assert "v1.0.0-rc.1" in capsys.readouterr().out
    shipping.cut(repo, stable=True)

    text = (repo / ".claude/worktrees/release-v1.0.0/CHANGELOG.md").read_text()
    assert text.count("## v1.0.0") == 1
    entry = shipping.changelog_entry(text, "1.0.0")
    assert entry.index("grid format") < entry.index("The last of 0.x")


def test_status_names_the_milestone_the_backlog_plans_next(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    releases = repo / "docs/backlog/releases"
    releases.mkdir(parents=True)
    (releases / "v0.2.0.md").write_text("# v0.2.0 · Claude alone\n")
    publish(repo, "feat: one")

    release.show_release_status(repo)
    out = capsys.readouterr().out
    assert "the next release is the v0.2.0 milestone · Claude alone" in out
    assert "v0.1.1-rc.1" not in out

    (releases / "v0.1.1.md").write_text("# v0.1.1 · A patch first\n")
    release.show_release_status(repo)
    assert "v0.1.1-rc.1" in capsys.readouterr().out


def test_a_crash_of_the_grid_is_a_figure_of_the_sheet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_: Path) -> None:
        raise ValueError("boom")

    monkeypatch.setattr(quality_sheet, "score_repo", broken)
    assert "scoring ion-repo itself crashed (ValueError)" in quality_sheet.sheet_line(tmp_path)
