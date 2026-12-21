"""Tests for the nuxt preview script (`plugins/nuxt/scripts/preview.mjs`)."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

PREVIEW_SCRIPT = (
    Path(__file__).resolve().parent.parent / "plugins" / "nuxt" / "scripts" / "preview.mjs"
)

FAKE_PLAYWRIGHT = """
const fs = require('node:fs');
const path = require('node:path');

const devices = {
  'iPhone 16': {
    viewport: { width: 393, height: 852 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
    userAgent: 'iphone',
  },
  'Galaxy A55': {
    viewport: { width: 412, height: 915 },
    deviceScaleFactor: 2.625,
    isMobile: true,
    hasTouch: true,
    userAgent: 'a55',
  },
  'Galaxy S24': {
    viewport: { width: 360, height: 780 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
    userAgent: 's24',
  },
};

function makeElement(tag, classes, rect, overflowX = 'visible') {
  return {
    tagName: tag.toUpperCase(),
    id: '',
    className: classes,
    parentElement: null,
    _style: { display: 'block', visibility: 'visible', overflowX },
    getBoundingClientRect: () => rect,
    contains: () => false,
  };
}

const chromium = {
  async launch() {
    let currentRoute = '/';
    let currentWidth = 1920;
    const listeners = { console: [], pageerror: [] };
    const seenSizes = [];
    const seenUrls = [];

    const page = {
      on(event, cb) {
        if (listeners[event]) listeners[event].push(cb);
      },
      async goto(url) {
        seenUrls.push(url);
        currentRoute = new URL(url).pathname;
      },
      async waitForTimeout() {},
      async screenshot({ path: file }) {
        fs.writeFileSync(file, 'PNG');
      },
      async evaluate(fn) {
        if (fn.toString().includes('navigator.userAgent')) return 'FakeUA';
        const overflowRoute = currentRoute === '/overflow' && currentWidth < 900;
        const wideCard = makeElement(
          'div', 'wide-card', { left: 0, right: 900, width: 900, height: 80 }
        );
        const body = {
          parentElement: null,
          _style: { display: 'block', visibility: 'visible', overflowX: 'visible' },
          querySelectorAll: () => (overflowRoute ? [wideCard] : []),
        };
        wideCard.parentElement = body;
        globalThis.window = {
          innerWidth: currentWidth,
          getComputedStyle: (el) => el._style,
        };
        globalThis.document = {
          documentElement: { scrollWidth: overflowRoute ? 900 : currentWidth },
          body,
        };
        return fn();
      },
    };

    const session = {
      async send(method, params) {
        if (method === 'Emulation.setDeviceMetricsOverride') {
          currentWidth = params.width;
          seenSizes.push(`${params.width}x${params.height}`);
          if (currentRoute === '/console-err' && params.width === 360) {
            for (const cb of listeners.console) {
              cb({ type: () => 'error', text: () => 'Boom on mobile' });
            }
          }
        }
      },
    };

    return {
      async newContext() {
        return {
          async newPage() {
            return page;
          },
          async newCDPSession() {
            return session;
          },
        };
      },
      async close() {
        fs.writeFileSync(path.join(process.cwd(), 'seen-sizes.json'), JSON.stringify(seenSizes));
        fs.writeFileSync(path.join(process.cwd(), 'seen-urls.json'), JSON.stringify(seenUrls));
      },
    };
  },
};

module.exports = { chromium, devices };
"""


def _setup_fake_frontend(root: Path) -> None:
    (root / "package.json").write_text('{"name": "fake-front"}\n', encoding="utf-8")
    pw_dir = root / "node_modules" / "@playwright" / "test"
    pw_dir.mkdir(parents=True)
    (pw_dir / "index.js").write_text(FAKE_PLAYWRIGHT, encoding="utf-8")


def _run_preview(
    cwd: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    run_env = {**os.environ, **env} if env else None
    return subprocess.run(
        ["node", str(PREVIEW_SCRIPT), *args],
        cwd=cwd,
        env=run_env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_sweep_lists_only_faulty_routes_and_sizes(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    _setup_fake_frontend(tmp_path)
    out = tmp_path / "captures"

    result = _run_preview(
        tmp_path, "/clean", "/overflow", "/console-err", "--sweep", "--output", str(out)
    )

    assert result.returncode == 0, result.stderr
    lines = result.stdout.strip().splitlines()
    assert all("/clean" not in line for line in lines)
    assert any(
        line.startswith("/overflow\tgalaxy-s24\t")
        and "HORIZONTAL OVERFLOW" in line
        and "div.wide-card" in line
        for line in lines
    )
    assert any(
        line.startswith("/overflow\t820x1180\t") and "HORIZONTAL OVERFLOW" in line for line in lines
    )
    assert all(
        not (line.startswith("/overflow\t") and size in line)
        for line in lines
        for size in ("1440x900", "1920x1080", "2560x1440", "3840x2160")
    )
    assert any(
        line.startswith("/console-err\tgalaxy-s24\t") and "Boom on mobile" in line for line in lines
    )

    seen_sizes = json.loads((tmp_path / "seen-sizes.json").read_text(encoding="utf-8"))
    expected_sizes = (
        "393x852",
        "412x915",
        "360x780",
        "820x1180",
        "1440x900",
        "1920x1080",
        "2560x1440",
        "3840x2160",
    )
    for expected in expected_sizes:
        assert expected in seen_sizes


def test_sweep_prints_ok_when_no_faults(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    _setup_fake_frontend(tmp_path)

    result = _run_preview(tmp_path, "/clean", "--sweep", "--output", str(tmp_path / "out"))

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().startswith("OK: 0 faults")


def test_falls_back_to_cache_when_project_lacks_playwright(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    front = tmp_path / "front"
    front.mkdir()
    (front / "package.json").write_text('{"name": "fresh-nuxt"}\n', encoding="utf-8")

    cache = tmp_path / "pw-cache"
    pw_dir = cache / "node_modules" / "playwright"
    pw_dir.mkdir(parents=True)
    (cache / "package.json").write_text('{"private": true}\n', encoding="utf-8")
    (pw_dir / "index.js").write_text(FAKE_PLAYWRIGHT, encoding="utf-8")

    result = _run_preview(
        front,
        "/clean",
        "--sweep",
        "--output",
        str(tmp_path / "out"),
        env={"ION_PLAYWRIGHT_CACHE": str(cache)},
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().startswith("OK: 0 faults")


def test_preview_uses_worktree_dev_server_port_over_playwright_config(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    wt = tmp_path / "wt"
    wt.mkdir()
    _setup_fake_frontend(wt)
    (wt / ".playwright").mkdir()
    (wt / ".playwright" / "config").write_text("url=http://localhost:3000\n", encoding="utf-8")

    git_dir = tmp_path / "main-git" / "worktrees" / "wt"
    (git_dir / "ion-repo-dev").mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {git_dir}\n", encoding="utf-8")
    (git_dir / "ion-repo-dev" / "nuxt.json").write_text(
        json.dumps({"pid": os.getpid(), "port": 3007}), encoding="utf-8"
    )

    result = _run_preview(wt, "/clean", "--output", str(tmp_path / "out"))

    assert result.returncode == 0, result.stderr
    seen_urls = json.loads((wt / "seen-urls.json").read_text(encoding="utf-8"))
    assert seen_urls == ["http://localhost:3007/clean"]


def test_preview_reports_stopped_dev_server_instead_of_connection_refused(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    _setup_fake_frontend(tmp_path)
    (tmp_path / ".git" / "ion-repo-dev").mkdir(parents=True)
    (tmp_path / ".git" / "ion-repo-dev" / "nuxt.json").write_text(
        json.dumps({"pid": 999999, "port": 3007}), encoding="utf-8"
    )

    result = _run_preview(tmp_path, "/clean", "--output", str(tmp_path / "out"))

    assert result.returncode != 0
    assert "dev server (nuxt, pid 999999) stopped" in result.stderr
