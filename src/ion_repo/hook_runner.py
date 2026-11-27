"""The program that runs a repo's `.pre-commit-config.yaml`: prek (Rust, same configuration,
much faster) when the machine has it, pre-commit otherwise."""

import shutil

PREFERRED_RUNNER = "prek"
FALLBACK_RUNNER = "pre-commit"


def hook_runner() -> str:
    """prek when installed, else pre-commit (the command name)."""
    return PREFERRED_RUNNER if shutil.which(PREFERRED_RUNNER) else FALLBACK_RUNNER
