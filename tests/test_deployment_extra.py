"""Extra services of a VPS project: compose.extra.yaml and config/vps/<service>/Containerfile."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from test_deployment import VPS_ANSWERS
from test_template import generate

# deploy-remote.sh runs on the Linux server only: macOS ships Bash 3.2, without `local -A`.
needs_bash_4 = pytest.mark.skipif(
    subprocess.run(["bash", "-c", "declare -A probe"], capture_output=True, check=False).returncode
    != 0,
    reason="start_extra_services needs Bash 4, the server's",
)
SHA = "a" * 40
PREVIOUS_SHA = "b" * 40
EXTRA_COMPOSE = """\
services:
  publisher:
    image: localhost/demo_publisher:latest
    container_name: demo-publisher
    env_file:
      - backend/.env
      - publisher/.env
    user: "10001"
    volumes:
      - ./work:/work
      - ./publisher/keys:/keys:ro
      - /etc/ssl:/etc/ssl:ro
      - named:/data
volumes:
  named: {}
"""
FAKE_PODMAN = """\
#!/usr/bin/env bash
# Fake podman: images are lines "repo:tag" of $FAKE/images, in creation order.
echo "podman $*" >> "$FAKE/calls"
case "$1 $2" in
  "build "*)
    while [ $# -gt 0 ]; do [ "$1" = -t ] && echo "$2" >> "$FAKE/images"; shift; done ;;
  "tag "*) echo "$3" >> "$FAKE/images" ;;
  "image exists") grep -qxF "$3" "$FAKE/images" ;;
  "image prune") ;;
  "images "*)
    n=0
    while read -r line; do
      n=$((n + 1))
      [ "${line%:*}" = "$2" ] && printf '%03d|%s\\n' "$n" "${line##*:}"
    done < "$FAKE/images" ;;
  "rmi "*)
    grep -vxF "$2" "$FAKE/images" > "$FAKE/images.new" || true
    mv "$FAKE/images.new" "$FAKE/images" ;;
esac
exit 0
"""
FAKE_COMPOSE = """\
#!/usr/bin/env bash
echo "podman-compose $*" >> "$FAKE/calls"
case "$*" in *"$FAKE_FAIL_ON"*) [ -z "${FAKE_FAIL_ON:-}" ] || exit 1 ;; esac
"""
# `install -o` needs root: the owner asked for is logged, the rest is done.
FAKE_INSTALL = """\
#!/usr/bin/env bash
args=()
while [ $# -gt 0 ]; do
  case "$1" in
    -o | -g) echo "owner $1 $2" >> "$FAKE/calls"; shift 2 ;;
    *) args+=("$1"); shift ;;
  esac
done
exec /usr/bin/install "${args[@]}"
"""


class Server:
    """The deploy-remote.sh functions, run on a fake server folder with a fake podman."""

    def __init__(self, tmp_path: Path, project_dir: Path) -> None:
        self.root = tmp_path / "opt"
        self.build = tmp_path / "build"
        self.fake = tmp_path / "fake"
        self.root.mkdir()
        self.fake.mkdir()
        (self.fake / "images").touch()
        bin_dir = self.fake / "bin"
        bin_dir.mkdir()
        for name, text in (
            ("podman", FAKE_PODMAN),
            ("podman-compose", FAKE_COMPOSE),
            ("install", FAKE_INSTALL),
        ):
            (bin_dir / name).write_text(text)
            (bin_dir / name).chmod(0o755)
        script = (project_dir / "config/vps/deploy-remote.sh").read_text()
        script = script.replace('ROOT="/opt/$NAME"', f'ROOT="{self.root}"')
        script = script.replace('BUILD="/opt/$NAME-build"', f'BUILD="{self.build}"')
        script = script.replace('LOG_DIR="/var/log/$NAME-deploy"', f'LOG_DIR="{tmp_path}/log"')
        self.script = tmp_path / "deploy-remote-under-test.sh"
        self.script.write_text(script.split('case "${1:-}" in')[0])

    def add_extra(self, *, env_files: bool = True) -> None:
        folder = self.build / "config/vps"
        (folder / "publisher").mkdir(parents=True)
        (folder / "publisher/Containerfile").write_text("ARG MAIN_IMAGE\nFROM ${MAIN_IMAGE}\n")
        (folder / "compose.extra.yaml").write_text(EXTRA_COMPOSE)
        if env_files:
            (self.root / "backend").mkdir()
            (self.root / "backend/.env").touch()
            (self.root / "publisher").mkdir()
            (self.root / "publisher/.env").touch()

    def run(self, body: str, **env: str) -> subprocess.CompletedProcess[str]:
        driver = f'source "{self.script}"\nLOG=/dev/null; TARGET={SHA}; TAG="$(tag_of $TARGET)"\n'
        driver += "wait_for_version() { return 0; }\n" + body
        full_env = {
            **os.environ,
            **env,
            "FAKE": str(self.fake),
            "PATH": f"{self.fake / 'bin'}:{os.environ['PATH']}",
        }
        return subprocess.run(
            ["bash", "-c", driver], capture_output=True, text=True, env=full_env, check=False
        )

    @property
    def calls(self) -> list[str]:
        return (self.fake / "calls").read_text().splitlines()

    @property
    def images(self) -> list[str]:
        return (self.fake / "images").read_text().splitlines()


@pytest.fixture
def server(tmp_path: Path) -> Server:
    return Server(tmp_path, generate(tmp_path / "demo", **VPS_ANSWERS))


def test_the_extra_stack_passes_podman_compose_config(tmp_path: Path) -> None:
    if shutil.which("podman-compose") is None:
        pytest.skip("podman-compose is not installed")
    project_dir = generate(tmp_path / "demo", **VPS_ANSWERS)
    (project_dir / "config/vps/compose.extra.yaml").write_text(EXTRA_COMPOSE)
    (project_dir / "config/vps/publisher").mkdir()
    (project_dir / "config/vps/publisher/Containerfile").write_text("FROM scratch\n")

    done = subprocess.run(
        ["podman-compose", "-f", "compose.yaml", "-f", "compose.extra.yaml", "config"],
        cwd=project_dir / "config/vps",
        env={**os.environ, "POSTGRES_PASSWORD": "x"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert done.returncode == 0, done.stderr
    assert "publisher" in done.stdout


def test_extra_images_are_built_from_the_main_image_and_tagged_by_commit(server: Server) -> None:
    server.add_extra()

    done = server.run("build_extra_images")

    assert done.returncode == 0, done.stderr
    build = next(call for call in server.calls if call.startswith("podman build"))
    assert "--build-arg MAIN_IMAGE=localhost/demo_backend:" + SHA[:12] in build
    assert f"-f {server.build}/config/vps/publisher/Containerfile" in build
    assert build.endswith(f"-t localhost/demo_publisher:{SHA[:12]} {server.build}")
    assert server.images == [f"localhost/demo_publisher:{SHA[:12]}"]


def test_a_folder_without_compose_extra_yaml_is_not_an_extra_image(server: Server) -> None:
    server.add_extra()
    (server.build / "config/vps/compose.extra.yaml").unlink()

    done = server.run("build_extra_images; install_extra_files")

    assert done.returncode == 0, done.stderr
    assert server.images == []
    assert not (server.root / "compose.extra.yaml").exists()


@needs_bash_4
def test_the_switch_retags_extra_images_and_recreates_the_services(server: Server) -> None:
    server.add_extra()

    done = server.run(
        "build_extra_images; install_extra_files; switch_to $TARGET; start_extra_services"
    )

    assert done.returncode == 0, done.stderr
    assert "localhost/demo_publisher:latest" in server.images
    up = [call for call in server.calls if call.startswith("podman-compose") and " up " in call]
    assert (
        up[-1] == "podman-compose -f compose.yaml -f compose.extra.yaml"
        " up -d --no-deps --force-recreate publisher"
    )
    assert (server.root / "work").is_dir()
    assert (server.root / "publisher/keys").is_dir()
    assert not (server.root / "etc").exists()
    assert "owner -o 10001" in server.calls


@needs_bash_4
def test_an_extra_service_without_its_env_file_is_not_started(server: Server) -> None:
    server.add_extra(env_files=False)

    done = server.run(
        "build_extra_images; install_extra_files; switch_to $TARGET; start_extra_services"
    )

    assert done.returncode == 0, done.stderr
    assert "Extra service publisher not started: publisher/.env is missing" in done.stderr
    assert not any(" up " in call and "publisher" in call for call in server.calls)
    assert not (server.root / "work").exists()


@needs_bash_4
def test_the_rollback_brings_back_the_previous_extra_files_and_images(server: Server) -> None:
    server.add_extra()
    previous = "localhost/demo_publisher:" + PREVIOUS_SHA[:12]
    (server.fake / "images").write_text(f"localhost/demo_backend:{PREVIOUS_SHA[:12]}\n{previous}\n")
    (server.root / "compose.extra.yaml").write_text("services: {}\n")
    (server.root / "EXTRA_IMAGES").write_text("publisher\n")

    done = server.run("build_extra_images; install_extra_files; rollback_to " + PREVIOUS_SHA)

    assert done.returncode == 0, done.stderr
    assert (server.root / "compose.extra.yaml").read_text() == "services: {}\n"
    assert any(
        call == f"podman tag {previous} localhost/demo_publisher:latest" for call in server.calls
    )
    assert (server.root / "DEPLOYED").read_text().strip() == PREVIOUS_SHA


def test_the_rollback_removes_extras_the_previous_version_did_not_have(server: Server) -> None:
    server.add_extra()
    (server.fake / "images").write_text(f"localhost/demo_backend:{PREVIOUS_SHA[:12]}\n")
    (server.root / "compose.yaml.previous").write_text("services: {}\n")

    done = server.run("build_extra_images; install_extra_files; rollback_to " + PREVIOUS_SHA)

    assert done.returncode == 0, done.stderr
    assert not (server.root / "compose.extra.yaml").exists()
    assert (server.root / "EXTRA_IMAGES").read_text() == ""


def test_extra_images_are_pruned_beyond_keep_images(server: Server) -> None:
    server.add_extra()
    shas = [f"{n:012x}" for n in range(1, 8)]
    (server.fake / "images").write_text(
        "".join(f"localhost/demo_publisher:{sha}\n" for sha in shas)
    )
    (server.root / "EXTRA_IMAGES").write_text("publisher\n")

    done = server.run(f"TARGET={shas[-1]}; PREV={shas[-2]}; prune_images")

    assert done.returncode == 0, done.stderr
    assert server.images == [f"localhost/demo_publisher:{sha}" for sha in shas[2:]]


def test_without_extra_files_nothing_changes(server: Server) -> None:
    (server.build / "config/vps").mkdir(parents=True)

    done = server.run(
        "build_extra_images; install_extra_files; switch_to $TARGET;"
        " start_extra_services; compose ps"
    )

    assert done.returncode == 0, done.stderr
    assert sorted(path.name for path in server.root.iterdir()) == []
    assert "podman-compose -f compose.yaml ps" in server.calls
    assert not any("publisher" in call for call in server.calls)


def test_the_switch_script_passes_shellcheck(tmp_path: Path) -> None:
    if shutil.which("shellcheck") is None:
        pytest.skip("shellcheck is not installed")
    script = generate(tmp_path / "demo", **VPS_ANSWERS) / "config/vps/deploy-remote.sh"

    subprocess.run(["shellcheck", "-x", str(script)], check=True)


@needs_bash_4
def test_a_failing_extra_service_leaves_the_version_in_service_recorded(server: Server) -> None:
    server.add_extra()
    (server.fake / "images").write_text(f"localhost/demo_backend:{PREVIOUS_SHA[:12]}\n")
    (server.root / "compose.extra.yaml").write_text(EXTRA_COMPOSE)

    done = server.run(
        "build_extra_images; install_extra_files; rollback_to " + PREVIOUS_SHA,
        FAKE_FAIL_ON="--force-recreate publisher",
    )

    assert done.returncode != 0
    assert (server.root / "DEPLOYED").read_text().strip() == PREVIOUS_SHA
    assert f"main service online on {PREVIOUS_SHA[:12]}, extra services not started: publisher" in (
        done.stderr
    )


def test_deploy_records_the_version_before_starting_the_extra_services(server: Server) -> None:
    deploy = server.script.read_text().split("cmd_deploy() {")[1]

    assert deploy.index('echo "$TARGET" > DEPLOYED') < deploy.index("start_extra_services")
    assert deploy.index("> DEPLOYED.previous") < deploy.index("start_extra_services")


@needs_bash_4
def test_the_folders_of_a_skipped_service_are_not_created_but_the_others_are(
    server: Server,
) -> None:
    server.add_extra()
    (server.build / "config/vps/compose.extra.yaml").write_text(
        EXTRA_COMPOSE.replace(
            "volumes:\n  named",
            "  other:\n    image: x\n    env_file: missing.env\n"
            "    volumes:\n      - ./skipped:/s\nvolumes:\n  named",
        )
    )
    (server.root / "missing.env").unlink(missing_ok=True)

    done = server.run("install_extra_files; start_extra_services")

    assert done.returncode == 0, done.stderr
    assert (server.root / "work").is_dir()
    assert not (server.root / "skipped").exists()
