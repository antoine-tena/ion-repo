"""Open a page, file or folder on the person's desktop (WSL, macOS, Linux)."""

import re
import shutil
import subprocess
from pathlib import Path

from ion_repo.config import detect_system
from ion_repo.shell import KilnError

URL_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
WINDOWS_APP_PATHS = (
    r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
    r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
    r"HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths",
)
BROWSER_ALIASES = {
    "brave": "brave.exe",
    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "firefox": "firefox.exe",
}
REGISTRY_VALUE = re.compile(r"REG_(?:EXPAND_)?SZ\s+(.+)$")


def is_url(target: str) -> bool:
    """True when `target` is a URL with an explicit scheme (`http://`, `file://`, ...)."""
    return bool(URL_SCHEME.match(target))


def _existing_path(target: str) -> Path:
    path = Path(target).expanduser()
    if not path.exists():
        raise KilnError(f"path not found: {target}")
    return path.resolve()


def _wslpath(flag: str, value: str) -> str:
    try:
        result = subprocess.run(
            ["wslpath", flag, value],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError as error:
        raise KilnError("wslpath not found") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.strip() or str(error)
        raise KilnError(f"wslpath {flag} failed for {value}: {detail}") from error
    return result.stdout.strip()


def _windows_exe_name(browser: str) -> str:
    lowered = browser.lower()
    if lowered in BROWSER_ALIASES:
        return BROWSER_ALIASES[lowered]
    return browser if lowered.endswith(".exe") else f"{browser}.exe"


def find_windows_browser(browser: str) -> str:
    """Finds `browser` in Windows' App Paths registry keys, returning its WSL path."""
    exe_name = _windows_exe_name(browser)
    for root_key in WINDOWS_APP_PATHS:
        try:
            result = subprocess.run(
                ["reg.exe", "query", f"{root_key}\\{exe_name}", "/ve"],
                capture_output=True,
                text=True,
                # The console's code page, not UTF-8, on a localized Windows.
                errors="replace",
                check=False,
            )
        except FileNotFoundError:
            break
        if result.returncode != 0:
            continue
        for line in result.stdout.splitlines():
            if match := REGISTRY_VALUE.search(line):
                win_exe = match.group(1).strip().strip('"')
                if win_exe:
                    return win_exe if win_exe.startswith("/") else _wslpath("-u", win_exe)
    if found := shutil.which(exe_name):
        return found
    raise KilnError(f"browser not found on Windows: {browser}")


def _powershell_quoted(text: str) -> str:
    """`text` as a PowerShell literal, which curly quotes would also close."""
    return "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", text) + "'"


def _windows_browser_command(browser: str, target: str) -> list[str]:
    exe = find_windows_browser(browser)
    if "/WindowsApps/" not in exe:
        return [exe, target]
    # A Store package's executable is refused to WSL: Windows starts it by name.
    name = _powershell_quoted(_windows_exe_name(browser))
    quoted_target = '"' + target.replace('"', "%22") + '"'
    start = f"Start-Process -FilePath {name} -ArgumentList {_powershell_quoted(quoted_target)}"
    return ["powershell.exe", "-NoProfile", "-Command", start]


def _launch(cmd: list[str], *, detach: bool = False, check: bool = True) -> None:
    try:
        if detach:
            subprocess.Popen(
                cmd,
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        subprocess.run(cmd, check=check)
    except FileNotFoundError as error:
        raise KilnError(f"command not found: {cmd[0]}") from error
    except subprocess.CalledProcessError as error:
        raise KilnError(f"failed to open with {cmd[0]} (exit {error.returncode})") from error


def open_target(target: str, *, browser: str | None = None, system: str | None = None) -> None:
    """Opens `target` (URL, file or folder) on the host desktop, translating paths on WSL."""
    resolved_path = None if is_url(target) else _existing_path(target)
    resolved_system = system or detect_system()

    if resolved_system == "wsl":
        win_target = target if resolved_path is None else _wslpath("-w", str(resolved_path))
        if browser:
            _launch(_windows_browser_command(browser, win_target), detach=True)
            return
        if resolved_path is not None and resolved_path.is_dir():
            # explorer.exe exits with 1 even when it opens the folder.
            _launch(["explorer.exe", win_target], check=False)
            return
        _launch(["rundll32.exe", "url.dll,FileProtocolHandler", win_target])
        return

    desktop_target = target if resolved_path is None else str(resolved_path)
    if resolved_system == "macos":
        cmd = ["open", "-a", browser, desktop_target] if browser else ["open", desktop_target]
        _launch(cmd)
        return

    if resolved_system == "linux":
        if browser:
            exe = shutil.which(browser) or shutil.which(browser.lower())
            if exe is None:
                raise KilnError(f"browser not found: {browser}")
            _launch([exe, desktop_target], detach=True)
            return
        _launch(["xdg-open", desktop_target])
        return

    raise KilnError(f"unsupported system: {resolved_system}")
