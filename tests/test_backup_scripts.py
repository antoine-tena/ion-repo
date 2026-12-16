"""The server's `backup.sh` and `restore-test.sh`, run for real with restic against a local
repository. `/root` and `/opt` point into the test folder; `podman` (the database) and `rclone`
(the bucket, here a folder) are stand-ins."""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from test_deployment import VPS_ANSWERS
from test_template import generate

pytestmark = pytest.mark.skipif(shutil.which("restic") is None, reason="restic is not installed")

PODMAN = """#!/usr/bin/env bash
if [ -n "${PODMAN_LOG:-}" ]; then
  printf '%s\\n' "$*" >> "$PODMAN_LOG"
fi
if [ -n "${PODMAN_FAIL_PATTERN:-}" ] && [[ "$*" == *"$PODMAN_FAIL_PATTERN"* ]]; then
  echo "simulated failure: $PODMAN_FAIL_PATTERN" >&2
  exit 1
fi
case "$*" in
  *pg_dump*) date +%s%N ;;
  *psql*) echo 3 ;;
  *inspect*) echo "docker.io/library/postgres:16-alpine" ;;
esac
"""

# `rclone sync` and `rclone lsf` as the scripts call them: the bucket `source:<b>` is $BUCKETS/<b>.
RCLONE = """#!/usr/bin/env bash
set -euo pipefail
command="$1"
shift
paths=()
min_age=0
while [ $# -gt 0 ]; do
  case "$1" in
    --min-age) min_age="${2%s}" && shift ;;
    -*) ;;
    *) paths+=("$1") ;;
  esac
  shift
done
source="$BUCKETS/${paths[0]#source:}"
case "$command" in
  sync) rm -rf "${paths[1]}" && cp -a "$source" "${paths[1]}" ;;
  lsf)
    limit=$(($(date +%s) - min_age))
    cd "$source"
    find . -type f -printf '%T@ %P\\n' | while read -r time object; do
      [ "${time%.*}" -gt "$limit" ] || echo "$object"
    done
    ;;
esac
"""


class Server:
    def __init__(self, folder: Path) -> None:
        project = generate(folder / "demo", **VPS_ANSWERS)
        self.root = folder / "root"
        self.opt = folder / "opt"
        self.buckets = folder / "buckets"
        stubs = folder / "stubs"
        for made in (self.root, self.opt / "demo/backend", self.buckets, stubs):
            made.mkdir(parents=True)
        (self.opt / "demo/backend/.env").write_text(
            "DJANGO_SECRET_KEY=test-secret\n"
            "DATABASE_URL=postgres://prod:secret@127.0.0.1:5432/prod\n"
            "REDIS_URL=redis://127.0.0.1:6379/0\n"
        )
        for name, content in (("podman", PODMAN), ("rclone", RCLONE)):
            (stubs / name).write_text(content)
            (stubs / name).chmod(0o755)
        self.scripts = {}
        for name in ("backup", "restore-test"):
            text = (project / f"config/vps/{name}.sh").read_text()
            text = text.replace("/root", str(self.root)).replace("/opt/", f"{self.opt}/")
            (folder / f"{name}.sh").write_text(text)
            self.scripts[name] = folder / f"{name}.sh"
        # As under systemd: no HOME.
        self.environment = {
            "PATH": f"{stubs}:{os.environ['PATH']}",
            "BUCKETS": str(self.buckets),
        }
        self.restic = {
            "RESTIC_REPOSITORY": str(folder / "repository"),
            "RESTIC_PASSWORD": "test",
        }
        env = "".join(f"{key}={value}\n" for key, value in self.restic.items())
        (self.root / ".restic-env").write_text(env)

    def list_buckets(self, *names: str) -> None:
        for name in names:
            (self.buckets / name).mkdir(exist_ok=True)
        (self.opt / "demo/backup.env").write_text(
            f'BACKUP_BUCKETS="{" ".join(names)}"\n'
            "BACKUP_S3_ENDPOINT=https://example.invalid\n"
            "BACKUP_S3_ACCESS_KEY_ID=read\n"
            "BACKUP_S3_SECRET_ACCESS_KEY=only\n"
        )

    def put(self, bucket: str, key: str, content: str) -> None:
        path = self.buckets / bucket / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        # Uploaded well before the backup that follows.
        os.utime(path, (path.stat().st_mtime - 60,) * 2)

    def run(self, script: str, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(self.scripts[script]), *arguments],
            env=self.environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def snapshots(self, tag: str) -> list[dict[str, object]]:
        listed = subprocess.run(
            ["restic", "--no-cache", "snapshots", "--json", "--tag", tag],
            env=os.environ | self.restic,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(listed.stdout) or []


@pytest.fixture
def server(tmp_path: Path) -> Server:
    return Server(tmp_path)


def test_the_retention_applies_to_dumps_whose_names_all_differ(server: Server) -> None:
    # Three dumps the same day: the day's latest stays, and the oldest, which restic keeps while
    # the policy is not filled. Grouped by path, all three would.
    for _ in range(3):
        done = server.run("backup")
        assert done.returncode == 0, done.stderr
        time.sleep(1)

    assert len(server.snapshots("demo")) == 2


def test_restic_keeps_its_cache_without_a_home(server: Server) -> None:
    done = server.run("backup")

    assert done.returncode == 0, done.stderr
    assert "unable to open cache" not in done.stderr
    assert any((server.root / ".cache/restic").iterdir())


def test_a_deleted_object_comes_back_from_the_copy(server: Server, tmp_path: Path) -> None:
    server.list_buckets("photos", "media")
    server.put("photos", "client/a photo.jpg", "first")
    server.put("media", "course.pdf", "second")
    done = server.run("backup")
    assert done.returncode == 0, done.stderr
    (server.buckets / "photos/client/a photo.jpg").unlink()

    assert len(server.snapshots("demo-bucket-media")) == 1
    subprocess.run(
        [
            *("restic", "--no-cache", "restore", "latest", "--tag", "demo-bucket-photos"),
            *("--target", str(tmp_path / "back")),
        ],
        env=os.environ | server.restic,
        check=True,
        capture_output=True,
    )
    restored = Path(f"{tmp_path}/back{server.root}/backups/buckets/photos/client/a photo.jpg")
    assert restored.read_text() == "first"


def test_a_pre_deploy_backup_leaves_the_buckets_alone(server: Server) -> None:
    server.list_buckets("photos")

    done = server.run("backup", "pre-deploy")

    assert done.returncode == 0, done.stderr
    assert not (server.root / "backups/buckets").exists()


def test_buckets_without_anywhere_to_copy_them_fail(server: Server) -> None:
    server.list_buckets("photos")
    (server.root / ".restic-env").unlink()

    done = server.run("backup")

    assert done.returncode == 1
    assert "FAILED" in done.stderr


def test_a_bucket_name_that_leaves_the_mirror_folder_is_refused(server: Server) -> None:
    server.list_buckets("photos")
    settings = server.opt / "demo/backup.env"
    settings.write_text(settings.read_text().replace('"photos"', '"../.."'))

    done = server.run("backup")

    assert done.returncode == 1
    assert "FAILED" in done.stderr


def test_the_restore_test_passes_despite_changes_made_since_the_backup(server: Server) -> None:
    server.list_buckets("photos")
    server.put("photos", "kept.jpg", "kept")
    server.put("photos", "removed.jpg", "removed")
    assert server.run("backup").returncode == 0
    (server.buckets / "photos/removed.jpg").unlink()
    (server.buckets / "photos/added-since.jpg").write_text("new")
    os.utime(server.buckets / "photos/added-since.jpg", (2**31, 2**31))

    done = server.run("restore-test")

    assert done.returncode == 0, done.stderr
    assert "bucket photos: 2 objects restored, 1 of the bucket checked" in done.stdout
    assert not list(server.root.glob("restore-test.*"))


def test_the_restore_test_fails_on_an_object_missing_from_the_copy(server: Server) -> None:
    server.list_buckets("photos")
    server.put("photos", "kept.jpg", "kept")
    assert server.run("backup").returncode == 0
    # Older than the snapshot, yet not in it.
    server.put("photos", "forgotten.jpg", "forgotten")

    done = server.run("restore-test")

    assert done.returncode == 1
    assert "forgotten.jpg" in done.stderr


def test_the_restore_test_runs_migrate_check_and_business_row_check(
    server: Server, tmp_path: Path
) -> None:
    assert server.run("backup").returncode == 0
    podman_log = tmp_path / "podman.log"
    server.environment["PODMAN_LOG"] = str(podman_log)

    done = server.run("restore-test")

    assert done.returncode == 0, done.stderr
    calls = podman_log.read_text()
    assert "python manage.py migrate --check" in calls
    assert "python manage.py shell -c" in calls
    assert "get_user_model()" in calls
    assert "Restore of " in done.stdout


def test_the_restore_test_fails_when_migrate_check_fails(server: Server) -> None:
    assert server.run("backup").returncode == 0
    server.environment["PODMAN_FAIL_PATTERN"] = "migrate --check"

    done = server.run("restore-test")

    assert done.returncode == 1


def test_the_restore_test_fails_when_business_row_check_fails(server: Server) -> None:
    assert server.run("backup").returncode == 0
    server.environment["PODMAN_FAIL_PATTERN"] = "manage.py shell"

    done = server.run("restore-test")

    assert done.returncode == 1
