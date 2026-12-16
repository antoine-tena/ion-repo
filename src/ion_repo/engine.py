"""The template engine: Copier, or ion-render when `ION_REPO_ENGINE=ion-render`. Copier stays the
default until ion-render's parity is proven. What ion-render's contract cannot do yet goes to
Copier whatever the setting: the questionnaire, a copy without a revision to take, and the
pieces of other Ion tools (`pieces.py` updates them with Copier itself)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ion_repo.shell import KilnError

ENGINE_VARIABLE = "ION_REPO_ENGINE"
ION_RENDER = "ion-render"
CONTRACT_VERSION = 1


def uses_ion_render() -> bool:
    return os.environ.get(ENGINE_VARIABLE) == ION_RENDER


def copy(
    source: str,
    destination: Path,
    *,
    data: Mapping[str, object],
    vcs_ref: str | None,
    user_defaults: Mapping[str, object] | None = None,
    defaults: bool = True,
    **copier_options: Any,  # noqa: ANN401
) -> None:
    """A revision rendered into a new directory."""
    if uses_ion_render() and defaults and vcs_ref is not None:
        _call(
            "render",
            {
                "template": {"url": source, "ref": vcs_ref},
                "answers": dict(data),
                "defaults": dict(user_defaults or {}),
                "destination": str(destination),
            },
        )
        return
    import copier

    copier.run_copy(
        source,
        destination,
        data=dict(data),
        vcs_ref=vcs_ref,
        user_defaults=dict(user_defaults or {}),
        defaults=defaults,
        **copier_options,
    )


def update(
    root: Path,
    *,
    data: Mapping[str, object],
    vcs_ref: str,
    exclude: Sequence[str],
    **copier_options: Any,  # noqa: ANN401
) -> None:
    """The project moved to a revision, three-way, conflicts left inline."""
    if uses_ion_render():
        _call(
            "update",
            {
                "project": str(root),
                "template": {"ref": vcs_ref},
                "changes": dict(data),
                "defaults": {},
                "exclude": list(exclude),
            },
        )
        return
    import copier

    copier.run_update(
        root, data=dict(data), vcs_ref=vcs_ref, exclude=list(exclude), **copier_options
    )


def _call(command: str, request: Mapping[str, object]) -> dict[str, Any]:
    binary = shutil.which(ION_RENDER)
    if binary is None:
        raise KilnError(f"{ENGINE_VARIABLE}={ION_RENDER}, but no {ION_RENDER} on the PATH")
    completed = subprocess.run(
        [binary, command],
        input=json.dumps({"contract": CONTRACT_VERSION, **request}),
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        response: dict[str, Any] = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise KilnError(f"{ION_RENDER} {command} failed: {completed.stderr.strip()}") from error
    if completed.returncode != 0:
        message = response.get("error", {}).get("message", completed.stderr.strip())
        raise KilnError(f"{ION_RENDER} {command} failed: {message}")
    return response
