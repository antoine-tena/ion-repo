"""Tests for opt-in anonymous telemetry (`ion_repo.telemetry`)."""

import http.server
import io
import json
import threading
import time
from pathlib import Path

import pytest

from ion_repo import cli, telemetry
from ion_repo.config import UserConfig, load_config, save_config
from ion_repo.machine import apply_machine
from ion_repo.shell import KilnError


def test_machine_setting_telemetry_on_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    updated = apply_machine(UserConfig(), ["telemetry=on"])
    assert updated.telemetry == "on"
    save_config(updated)
    assert load_config().telemetry == "on"

    updated_off = apply_machine(updated, ["telemetry=off"])
    assert updated_off.telemetry == "off"
    save_config(updated_off)
    assert load_config().telemetry == "off"

    with pytest.raises(KilnError, match="telemetry"):
        apply_machine(UserConfig(), ["telemetry=maybe"])


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({}, False),
        ({"ION_REPO_NO_TELEMETRY": "1"}, True),
        ({"ION_REPO_NO_TELEMETRY": "true"}, True),
        ({"CI": "true"}, True),
        ({"CI": "1"}, True),
        ({"CI": "false"}, False),
    ],
)
def test_is_disabled_by_env(env: dict[str, str], expected: bool) -> None:
    assert telemetry.is_disabled_by_env(env) is expected


def test_ensure_telemetry_defaults_to_off_and_asks_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("ION_REPO_NO_TELEMETRY", raising=False)

    # Non-interactive: keeps None without writing config.
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert telemetry.ensure_telemetry(UserConfig()).telemetry is None

    # Interactive, pressing Enter defaults to "off" and persists it.
    class _TtyInput(io.StringIO):
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr("sys.stdin", _TtyInput("\n"))
    chosen = telemetry.ensure_telemetry(UserConfig())
    assert chosen.telemetry == "off"
    assert load_config().telemetry == "off"

    # Interactive, already answered: never prompts again.
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("should not prompt twice"))
    assert telemetry.ensure_telemetry(chosen).telemetry == "off"


def test_ensure_telemetry_accepts_yes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("ION_REPO_NO_TELEMETRY", raising=False)

    class _TtyInput(io.StringIO):
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr("sys.stdin", _TtyInput("y\n"))
    chosen = telemetry.ensure_telemetry(UserConfig())
    assert chosen.telemetry == "on"


def test_build_event_contains_only_safe_fields(tmp_path: Path) -> None:
    secret_repo = tmp_path / "private-client-repo"
    event_a = telemetry.build_event(
        "check",
        outcome="ok",
        duration_ms=42,
        config=UserConfig(system="linux", telemetry="on"),
        stack="django+nuxt",
        env={"ION_REPO_TELEMETRY_KEY": "phc_test"},
    )
    event_b = telemetry.build_event(
        "check",
        outcome="ok",
        duration_ms=42,
        config=UserConfig(system="linux", telemetry="on"),
        stack="django+nuxt",
        env={"ION_REPO_TELEMETRY_KEY": "phc_test"},
    )
    assert event_a["event"] == "ion_repo_command"
    assert event_a["distinct_id"] != event_b["distinct_id"]
    props = event_a["properties"]
    assert isinstance(props, dict)
    assert set(props) == {"version", "command", "outcome", "duration_ms", "os", "stack"}
    assert props["command"] == "check"
    assert props["outcome"] == "ok"
    assert props["duration_ms"] == 42
    assert props["os"] == "linux"
    assert props["stack"] == "django+nuxt"
    serialized = json.dumps(event_a)
    assert str(secret_repo) not in serialized
    assert "private-client-repo" not in serialized


def test_record_command_respects_opt_in_and_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    received: list[dict[str, object]] = []

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            received.append(json.loads(self.rfile.read(length)))
            self.send_response(200)
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        endpoint = f"http://127.0.0.1:{server.server_address[1]}/capture/"
        monkeypatch.setenv("ION_REPO_TELEMETRY_ENDPOINT", endpoint)
        monkeypatch.setenv("ION_REPO_TELEMETRY_KEY", "phc_test_key")
        monkeypatch.delenv("CI", raising=False)
        monkeypatch.delenv("ION_REPO_NO_TELEMETRY", raising=False)

        started = time.monotonic()
        # Opt-out or unset: never sends.
        assert not telemetry.record_command(
            "status", started=started, outcome="ok", config=UserConfig(telemetry=None)
        )
        assert not telemetry.record_command(
            "status", started=started, outcome="ok", config=UserConfig(telemetry="off")
        )
        assert received == []

        # Disabled by env even when telemetry="on": never sends.
        monkeypatch.setenv("ION_REPO_NO_TELEMETRY", "1")
        assert not telemetry.record_command(
            "status", started=started, outcome="ok", config=UserConfig(telemetry="on")
        )
        monkeypatch.delenv("ION_REPO_NO_TELEMETRY")

        monkeypatch.setenv("CI", "true")
        assert not telemetry.record_command(
            "status", started=started, outcome="ok", config=UserConfig(telemetry="on")
        )
        monkeypatch.delenv("CI")
        assert received == []

        # Opted in and allowed: sends once.
        assert telemetry.record_command(
            "status",
            started=started,
            outcome="ok",
            config=UserConfig(system="linux", telemetry="on"),
        )
        assert len(received) == 1
        assert received[0]["properties"] == {
            "version": received[0]["properties"]["version"],  # type: ignore[index]
            "command": "status",
            "outcome": "ok",
            "duration_ms": received[0]["properties"]["duration_ms"],  # type: ignore[index]
            "os": "linux",
            "stack": telemetry.current_stack(),
        }
    finally:
        server.shutdown()
        server.server_close()


def test_send_event_fails_silently_without_key_or_server() -> None:
    event = telemetry.build_event("check", outcome="ok", duration_ms=1, env={})
    assert telemetry.send_event(event) is False

    event_with_key = telemetry.build_event(
        "check", outcome="ok", duration_ms=1, env={"ION_REPO_TELEMETRY_KEY": "phc_test"}
    )
    assert (
        telemetry.send_event(event_with_key, endpoint="http://127.0.0.1:1/capture/", timeout=0.1)
        is False
    )


def test_cli_records_outcome(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("ION_REPO_NO_TELEMETRY", raising=False)
    save_config(UserConfig(system="linux", telemetry="on"))

    recorded: list[tuple[str, str]] = []
    monkeypatch.setattr(
        telemetry,
        "record_command",
        lambda command, *, started, outcome, config=None: (
            recorded.append((command, outcome)) or True
        ),
    )
    monkeypatch.setattr("sys.argv", ["ion-repo", "set", "--global", "telemetry=on"])
    cli.main()
    assert recorded == [("set", "ok")]
