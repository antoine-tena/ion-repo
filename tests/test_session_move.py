"""`ion repo session move`: filing a Claude Code session under its repo afterwards."""

import json
import os
import time
from pathlib import Path

import pytest

from ion_repo import config, session_guess, session_move
from ion_repo.shell import KilnError


def _write_transcript(path: Path, entries: list[dict[str, object]], mtime: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")
    os.utime(path, (mtime, mtime))


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    code_dir = tmp_path / "code"
    repo = code_dir / "Polytech" / "mobilite"
    (repo / ".git").mkdir(parents=True)
    claude_dir = tmp_path / ".claude"
    (claude_dir / "projects").mkdir(parents=True)
    (claude_dir / "sessions").mkdir(parents=True)
    state_dir = tmp_path / "state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state_dir))
    monkeypatch.setattr(session_move, "CLAUDE_DIR", claude_dir)
    # Never the account or the home of whoever runs the tests.
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: config.UserConfig(code_dir=code_dir),
    )
    return code_dir, repo, claude_dir


def test_move_session_moves_transcript_and_dir_and_leaves_cwd_untouched(
    env: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    code_dir, repo, claude_dir = env
    old_time = time.time() - 3600
    src_proj = claude_dir / "projects" / session_move.encode_project_path(code_dir)
    sid = "11111111-2222-3333-4444-555555555555"
    src_jsonl = src_proj / f"{sid}.jsonl"
    _write_transcript(src_jsonl, [{"type": "user", "cwd": str(code_dir)}], old_time)
    (src_proj / sid / "sub").mkdir(parents=True)
    (src_proj / sid / "sub" / "note.txt").write_text("hi", encoding="utf-8")

    dst_jsonl = session_move.move_session(code_dir, sid, "Polytech/mobilite", now=time.time())

    assert not src_jsonl.exists()
    assert not (src_proj / sid).exists()
    assert dst_jsonl.is_file()
    assert not dst_jsonl.is_symlink()
    assert (dst_jsonl.parent / sid / "sub" / "note.txt").read_text(encoding="utf-8") == "hi"
    assert json.loads(dst_jsonl.read_text(encoding="utf-8").splitlines()[0])["cwd"] == str(code_dir)
    out = capsys.readouterr().out.strip()
    assert out == f"cd {repo} && claude --resume {sid}"


def test_refuses_active_session_by_env_or_recent_mtime(
    env: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    code_dir, repo, claude_dir = env
    src_proj = claude_dir / "projects" / session_move.encode_project_path(code_dir)
    sid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    now = time.time()
    _write_transcript(src_proj / f"{sid}.jsonl", [{"type": "user", "cwd": str(code_dir)}], now - 10)

    with pytest.raises(KilnError, match=f"ion repo session move {sid} {repo}"):
        session_move.move_session(code_dir, sid, str(repo), now=now)

    _write_transcript(
        src_proj / f"{sid}.jsonl", [{"type": "user", "cwd": str(code_dir)}], now - 3600
    )
    monkeypatch.setenv(session_move.SESSION_VARIABLE, sid)
    with pytest.raises(KilnError, match=f"ion repo session move {sid}"):
        session_move.move_session(code_dir, sid, str(repo), now=now)


def test_guess_repo_from_tools_and_bash_and_skips_multi_repo(
    env: tuple[Path, Path, Path],
) -> None:
    code_dir, repo, claude_dir = env
    other = code_dir / "Ion" / "repo"
    (other / ".git").mkdir(parents=True)
    repos = session_guess.repos_below(code_dir)
    old_time = time.time() - 3600

    single = claude_dir / "projects" / "tmp" / "s1.jsonl"
    _write_transcript(
        single,
        [
            {"type": "user", "cwd": str(code_dir)},
            {
                "type": "assistant",
                "cwd": str(code_dir),
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Edit",
                            "input": {"file_path": "Polytech/mobilite/a.py"},
                        },
                        {
                            "type": "tool_use",
                            "name": "Bash",
                            "input": {"command": "cd Polytech/mobilite && ls"},
                        },
                    ]
                },
            },
        ],
        old_time,
    )
    assert session_guess.guess_repo(single, code_dir, repos) == repo

    multi = claude_dir / "projects" / "tmp" / "s2.jsonl"
    _write_transcript(
        multi,
        [
            {
                "type": "assistant",
                "cwd": str(code_dir),
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Read",
                            "input": {"file_path": str(repo / "a.py")},
                        },
                        {
                            "type": "tool_use",
                            "name": "Read",
                            "input": {"file_path": str(other / "b.py")},
                        },
                    ]
                },
            }
        ],
        old_time,
    )
    assert session_guess.guess_repo(multi, code_dir, repos) is None


def test_guess_repo_remaps_old_paths(env: tuple[Path, Path, Path]) -> None:
    code_dir, repo, claude_dir = env
    old_repo = code_dir / "mobilite"
    repos = session_guess.repos_below(code_dir)
    transcript = claude_dir / "projects" / "tmp" / "s3.jsonl"
    _write_transcript(
        transcript,
        [
            {
                "type": "assistant",
                "cwd": str(code_dir),
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Read",
                            "input": {"file_path": str(old_repo / "x.py")},
                        }
                    ]
                },
            }
        ],
        time.time() - 3600,
    )
    assert session_guess.guess_repo(transcript, code_dir, repos, path_map={old_repo: repo}) == repo


def test_split_session_appends_tail_to_head_and_merges_missing_memory(
    env: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    code_dir, repo, claude_dir = env
    now = time.time()
    old_dir = tmp_path / "gone-old-repo"
    old_proj = claude_dir / "projects" / session_move.encode_project_path(old_dir)
    dst_proj = claude_dir / "projects" / session_move.encode_project_path(repo)
    sid = "split-session-id"

    _write_transcript(dst_proj / f"{sid}.jsonl", [{"type": "user", "seq": 1}], now - 7200)
    _write_transcript(
        old_proj / f"{sid}.jsonl",
        [{"type": "user", "cwd": str(old_dir), "seq": 2}],
        now - 3600,
    )
    (dst_proj / "memory").mkdir(parents=True)
    (dst_proj / "memory" / "MEMORY.md").write_text("- line A\n", encoding="utf-8")
    (old_proj / "memory").mkdir(parents=True)
    (old_proj / "memory" / "MEMORY.md").write_text("- line A\n- line B\n", encoding="utf-8")
    (old_proj / "memory" / "topic.md").write_text("details\n", encoding="utf-8")

    dst_jsonl = session_move.move_session(code_dir, sid, str(repo), now=now)

    lines = [json.loads(line) for line in dst_jsonl.read_text(encoding="utf-8").splitlines()]
    assert [line["seq"] for line in lines] == [1, 2]
    assert (dst_proj / "memory" / "MEMORY.md").read_text(encoding="utf-8") == "- line A\n- line B\n"
    assert (dst_proj / "memory" / "topic.md").read_text(encoding="utf-8") == "details\n"


def test_offer_moves_and_undo(env: tuple[Path, Path, Path]) -> None:
    code_dir, repo, claude_dir = env
    now = time.time()
    src_proj = claude_dir / "projects" / session_move.encode_project_path(code_dir)
    sid = "offer-session-id"
    src_jsonl = src_proj / f"{sid}.jsonl"
    _write_transcript(
        src_jsonl,
        [
            {
                "type": "assistant",
                "cwd": str(code_dir),
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Write",
                            "input": {"file_path": str(repo / "f.py")},
                        }
                    ]
                },
            }
        ],
        now - 3600,
    )

    offered = session_move.offer_moves(code_dir, now=now, ask=lambda _q: "y")
    assert offered == [(sid, repo)]
    assert not src_jsonl.exists()
    dst_jsonl = claude_dir / "projects" / session_move.encode_project_path(repo) / f"{sid}.jsonl"
    assert dst_jsonl.is_file()

    session_move.undo_last_move()
    assert src_jsonl.is_file()
    assert not dst_jsonl.exists()


def _projects(claude_dir: Path, folder: Path) -> Path:
    return claude_dir / "projects" / session_move.encode_project_path(folder)


def test_move_into_the_folder_already_holding_the_session_leaves_it_whole(
    env: tuple[Path, Path, Path],
) -> None:
    _code_dir, repo, claude_dir = env
    transcript = _projects(claude_dir, repo) / "filed.jsonl"
    _write_transcript(transcript, [{"seq": 1}], time.time() - 3600)
    before = transcript.read_bytes()

    with pytest.raises(KilnError, match="already"):
        session_move.move_session(repo, "filed", str(repo))

    assert transcript.read_bytes() == before


def test_undo_restores_a_split_session_and_its_memory(
    env: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    code_dir, repo, claude_dir = env
    now = time.time()
    old_dir = tmp_path / "gone"
    old_proj, dst_proj = _projects(claude_dir, old_dir), _projects(claude_dir, repo)
    head, tail = old_proj / "split.jsonl", dst_proj / "split.jsonl"
    _write_transcript(head, [{"cwd": str(old_dir), "seq": 1}], now - 7200)
    _write_transcript(tail, [{"seq": 2}], now - 3600)
    for folder, text in ((old_proj, "- old\n"), (dst_proj, "- new\n")):
        (folder / "memory").mkdir(parents=True)
        (folder / "memory" / "MEMORY.md").write_text(text, encoding="utf-8")
    (old_proj / "memory" / "topic.md").write_text("details\n", encoding="utf-8")
    before = head.read_bytes(), tail.read_bytes()

    moved = session_move.move_session(code_dir, "split", str(repo), now=now)
    assert [json.loads(line)["seq"] for line in moved.read_text().splitlines()] == [1, 2]
    session_move.undo_last_move()

    assert (head.read_bytes(), tail.read_bytes()) == before
    assert (old_proj / "memory" / "MEMORY.md").read_text() == "- old\n"
    assert (old_proj / "memory" / "topic.md").read_text() == "details\n"
    assert (dst_proj / "memory" / "MEMORY.md").read_text() == "- new\n"
    assert not (dst_proj / "memory" / "topic.md").exists()


def test_a_file_present_on_both_sides_of_a_session_folder_is_not_deleted(
    env: tuple[Path, Path, Path],
) -> None:
    code_dir, repo, claude_dir = env
    src_proj, dst_proj = _projects(claude_dir, code_dir), _projects(claude_dir, repo)
    _write_transcript(src_proj / "twice.jsonl", [{"seq": 1}], time.time() - 3600)
    for folder, text in ((src_proj, "source"), (dst_proj, "destination")):
        (folder / "twice").mkdir(parents=True)
        (folder / "twice" / "same.txt").write_text(text, encoding="utf-8")

    session_move.move_session(code_dir, "twice", str(repo))

    assert (dst_proj / "twice" / "same.txt").read_text() == "destination"
    assert (src_proj / "twice" / "same.txt").read_text() == "source"


def _reading(code_dir: Path, command: str) -> list[dict[str, object]]:
    block = {"type": "tool_use", "name": "Bash", "input": {"command": command}}
    return [{"type": "assistant", "cwd": str(code_dir), "message": {"content": [block]}}]


def test_guess_repo_follows_a_reorganised_folder_and_ignores_fragments(
    env: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    code_dir, repo, _claude_dir = env
    repos = session_guess.repos_below(code_dir)
    moved, noise = tmp_path / "moved.jsonl", tmp_path / "noise.jsonl"
    _write_transcript(moved, _reading(code_dir, f"cat {code_dir}/mobilite/src/a.py"), 0)
    _write_transcript(
        noise, _reading(code_dir, "curl https://example.org/mobilite; ls x/mobilite /y/Polytech"), 0
    )

    assert session_guess.guess_repo(moved, code_dir, repos) == repo
    assert session_guess.guess_repo(noise, code_dir, repos) is None


def test_the_account_in_use_and_a_folder_with_a_space(
    env: tuple[Path, Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code_dir, _repo, _claude_dir = env
    account = tmp_path / ".claude-second"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(account))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    spaced = code_dir / "my repo"
    spaced.mkdir()
    _write_transcript(
        _projects(account, code_dir) / "other.jsonl", [{"seq": 1}], time.time() - 3600
    )

    moved = session_move.move_session(code_dir, "other", str(spaced))

    assert moved.is_relative_to(account)
    assert capsys.readouterr().out.strip() == "cd ~/'code/my repo' && claude --resume other"
