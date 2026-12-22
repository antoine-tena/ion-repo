"""`/repo:release` compares the names `.env.example` declares with the host's secrets, with stubs
in place of `wrangler` and `ssh`; no value is ever read or printed (ion-repo#T-422)."""

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from test_template import generate

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/repo/scripts/host_secrets.py"
SKILL = ROOT / "plugins/repo/skills/release/SKILL.md"
sys.path.insert(0, str(SCRIPT.parent))
import host_secrets  # noqa: E402

CANARY = "canary-value-never-shown"
EXAMPLE = """\
# Copied to .env; no real value here.
NUXT_STRIPE_KEY=to-be-replaced
export NUXT_SESSION_PASSWORD=

# NUXT_COMMENTED_OUT=declares nothing
# Error reporting: optional, off while empty.
SENTRY_DSN=
SENTRY_ENVIRONMENT=production
# Anti-bot check.
TURNSTILE_KEY=  # optional
# Not optional: the mails leave through it.
NUXT_SMTP_PASSWORD=
"""
REQUIRED = ["NUXT_STRIPE_KEY", "NUXT_SESSION_PASSWORD", "NUXT_SMTP_PASSWORD"]


def stub(tmp_path: Path, name: str, body: str) -> dict[str, str]:
    """An environment whose PATH starts with a fake `name`."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / name).write_text(f"#!/bin/sh\n{body}\n")
    (bin_dir / name).chmod(0o755)
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}


def wrangler(tmp_path: Path, *names: str, code: int = 0) -> dict[str, str]:
    listed = ",".join(f'{{"name": "{name}", "type": "secret_text"}}' for name in names)
    return stub(tmp_path, "wrangler", f"echo '[{listed}]'\nexit {code}")


def check(
    tmp_path: Path, env: dict[str, str], *options: str, command: tuple[str, ...] = ("wrangler",)
) -> subprocess.CompletedProcess[str]:
    if not (tmp_path / ".env.example").exists():
        (tmp_path / ".env.example").write_text(EXAMPLE)
    arguments = [sys.executable, str(SCRIPT), "--example", ".env.example", *options]
    return subprocess.run(
        [*arguments, "--", *command],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def test_every_required_name_set_passes(tmp_path: Path) -> None:
    result = check(tmp_path, wrangler(tmp_path, *REQUIRED))
    assert result.returncode == 0, result.stdout
    assert "missing" not in result.stdout
    assert "NUXT_COMMENTED_OUT" not in result.stdout


def test_a_missing_secret_stops_with_the_command_that_sets_it(tmp_path: Path) -> None:
    env = wrangler(tmp_path, "NUXT_STRIPE_KEY", "NUXT_SMTP_PASSWORD")
    template = "ion repo token {name} --to 'wrangler secret put {name}'"
    result = check(tmp_path, env, "--set", template)
    assert result.returncode == 1
    assert "missing on the host: NUXT_SESSION_PASSWORD (.env.example)" in result.stdout
    command = "ion repo token NUXT_SESSION_PASSWORD --to 'wrangler secret put "
    assert command + "NUXT_SESSION_PASSWORD'" in result.stdout
    assert "NUXT_STRIPE_KEY" not in result.stdout


def test_an_optional_variable_only_warns(tmp_path: Path) -> None:
    result = check(tmp_path, wrangler(tmp_path, *REQUIRED))
    assert result.returncode == 0
    assert "optional, not set (warning only): SENTRY_DSN, SENTRY_ENVIRONMENT, TURNSTILE_KEY" in (
        result.stdout
    )


def test_a_variable_of_the_worker_config_counts_as_set(tmp_path: Path) -> None:
    (tmp_path / "wrangler.jsonc").write_text(
        '{\n  // the site\n  "name": "site", "routes": ["https://example.com/*"],\n'
        '  /* plain values */ "vars": {"NUXT_SMTP_PASSWORD": "x//y",},\n}\n'
    )
    env = wrangler(tmp_path, "NUXT_STRIPE_KEY", "NUXT_SESSION_PASSWORD")
    result = check(tmp_path, env, "--wrangler", "wrangler.jsonc")
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    ("body", "options"),
    [
        ("echo 'not logged in' >&2; exit 1", ()),
        ("echo '[{\"other\": 1}]'", ()),
        ("echo '[not json'", ()),
        ("echo '[]'", ("--wrangler", "absent.jsonc")),
        ("echo '[]'", ("--example", "absent/.env.example")),
    ],
)
def test_an_unreadable_host_or_file_proves_nothing(
    tmp_path: Path, body: str, options: tuple[str, ...]
) -> None:
    result = check(tmp_path, stub(tmp_path, "wrangler", body), *options)
    assert result.returncode == 2
    assert "nothing proven" in result.stdout


def test_a_command_listing_values_is_refused_without_printing_them(tmp_path: Path) -> None:
    env = stub(tmp_path, "ssh", f"echo 'NUXT_STRIPE_KEY={CANARY}'")
    result = check(tmp_path, env, command=("ssh", "deploy@server", "cat .env"))
    assert result.returncode == 2
    assert "names only" in result.stdout
    assert CANARY not in result.stdout + result.stderr


def test_the_skill_reads_a_server_env_by_names_only(tmp_path: Path) -> None:
    """The very ssh command of the skill, run by a fake ssh on a server's `.env` full of values."""
    server = tmp_path / "server/backend"
    server.mkdir(parents=True)
    (server / ".env").write_text(
        f"# NUXT_SESSION_PASSWORD={CANARY}\n"
        f"NUXT_STRIPE_KEY={CANARY}\n"
        f"export NUXT_SMTP_PASSWORD='{CANARY} with spaces'\n"
        "NUXT_SESSION_PASSWORD=\n"
    )
    found = re.search(r'-- ssh -o BatchMode=yes <host> "(sed [^\n]*)"$', SKILL.read_text(), re.M)
    assert found, "the skill's VPS command"
    remote = found[1].replace("<remotePath>", str(tmp_path / "server"))
    # What the shell running the skill's line does between double quotes: nothing, here.
    assert "$" not in remote and "`" not in remote
    listed = tmp_path / "listed"
    keep = f'for last; do :; done\nsh -c "$last" | tee {shlex.quote(str(listed))}'
    env = stub(tmp_path, "ssh", keep)

    command = ("ssh", "-o", "BatchMode=yes", "deploy@server", remote)
    result = check(tmp_path, env, command=command)

    assert listed.read_text().split() == ["NUXT_STRIPE_KEY", "NUXT_SMTP_PASSWORD"]
    assert result.returncode == 1
    assert "NUXT_SESSION_PASSWORD" in result.stdout
    assert CANARY not in result.stdout + result.stderr


def test_the_skill_vps_setting_command_appends_the_piped_secret(tmp_path: Path) -> None:
    """The command the skill gives for a missing name, run by a fake ssh: the secret arrives on
    stdin, as `ion repo token --to` pipes it."""
    server = tmp_path / "server/backend"
    server.mkdir(parents=True)
    (server / ".env").write_text("A=1\n")
    found = re.search(r'--set "(ion repo token \{name\} --to \'ssh [^\n]*)" --', SKILL.read_text())
    assert found, "the skill's VPS setting template"
    template = found[1].replace('\\"', '"')
    template = template.replace("<remotePath>", str(tmp_path / "server")).replace("<host>", "d@s")
    to_command = shlex.split(template.replace("{name}", "NUXT_KEY"))[-1]
    env = stub(tmp_path, "ssh", 'for last; do :; done\nsh -c "$last"')

    subprocess.run(shlex.split(to_command), input=CANARY, text=True, env=env, check=True)

    assert f"\nNUXT_KEY={CANARY}\n" in (server / ".env").read_text()


@pytest.mark.parametrize("backend", ["django", "fastapi"])
def test_the_generated_env_example_marks_what_a_server_may_leave_unset(
    tmp_path: Path, backend: str
) -> None:
    """What production never sets (off while empty, or set by the deploy) must not stop it."""
    root = generate(tmp_path, backend=backend, podman=True)
    names = host_secrets.declared((root / "backend/.env.example").read_text())
    expected = {"django": {"SENTRY_DSN", "TURNSTILE_SECRET_KEY", "DATABASE_URL"}, "fastapi": set()}
    assert {name for name, is_optional in names.items() if is_optional} == expected[backend]
