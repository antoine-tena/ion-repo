"""`ion-repo-ci`, the public satellite of the private ion-repo (ion-repo#T-482).

ion-repo is private: a public repository, an organisation's or a personal private one cannot call
its reusable workflows, nor check it out in CI. What a repo's CI needs is this folder, exported
from ion-repo at each release and pushed to `antoine-tena/ion-repo-ci` (public, MIT): the reusable
workflows, their actions, and the `charter` engine (`charter`, `charte`, `charter types`…) with the
modules it imports, as the package `ion_repo` of the distribution `ion-repo-ci`. ion-repo stays the
only place where any of it is edited.

Not exported, because they need the whole tool and so the private repository: `bot.yml`
(kiln-bot) and `score.yml`.
"""

import ast
import re
import shutil
from pathlib import Path

import yaml  # brought by copier

ORG_REPO = "antoine-tena/ion-repo-ci"
# The workflows of `.github/workflows/` a project's CI calls, and the names kept for the repos that
# still call them under their old ones.
CI_WORKFLOWS = (
    "api-contract",
    "charte",
    "charter",
    "contrat-api",
    "django",
    "infra",
    "maven",
    "mutation",
    "pnpm",
    "python",
    "sbom",
    "secrets",
    "securite",
    "security",
    "tauri",
    "vercel",
)
CI_ACTIONS = ("charte", "charter", "services")
ENGINE_ENTRY = "ion_repo.charter.cli"
# `ion_repo/__init__.py` of ion-repo resyncs a tool installed from a checkout: nothing to do here.
ENGINE_INIT = '"""The `charter` engine of ion-repo, exported to ion-repo-ci (ion-repo#T-482)."""\n'
# The packages the engine imports, which ion-repo's `pyproject.toml` has through Copier.
ENGINE_DEPENDENCIES = ("ion-score>=0.1.2", "packaging>=24", "pyyaml>=6")
# The `ci_pins` question of copier.yml, up to the blank line that ends it.
PIN_TABLE = re.compile(r"^ci_pins:\n(?:[ \t]+.*\n)+", re.MULTILINE)


def engine_modules(src: Path) -> list[Path]:
    """The files of `src/ion_repo` the `charter` command needs: everything in `charter/` and what
    it imports from the package, found in the code, never listed by hand."""
    package = src / "ion_repo"
    found: set[Path] = set(package.joinpath("charter").glob("*.py"))
    todo = [path for path in found]
    while todo:
        tree = ast.parse(todo.pop().read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            for name in names:
                path = src.joinpath(*name.split(".")).with_suffix(".py")
                if name.startswith("ion_repo.") and path.is_file() and path not in found:
                    found.add(path)
                    todo.append(path)
    return sorted(found - {package / "__init__.py"})


def export(root: Path, dest: Path, version: str) -> list[str]:
    """Writes the satellite into `dest` (created, never an existing folder), at `version`; returns
    its files, relative."""
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"{dest} is not empty")
    for name in CI_WORKFLOWS:
        workflow = Path(".github/workflows") / f"{name}.yml"
        _copy(root / workflow, dest / workflow)
    for name in CI_ACTIONS:
        shutil.copytree(root / "actions" / name, dest / "actions" / name)
    src = root / "src"
    (dest / "src/ion_repo").mkdir(parents=True)
    (dest / "src/ion_repo/__init__.py").write_text(ENGINE_INIT, encoding="utf-8")
    for path in engine_modules(src):
        _copy(path, dest / "src" / path.relative_to(src))
    _copy(root / "LICENSE", dest / "LICENSE")
    (dest / "pyproject.toml").write_text(_pyproject(version), encoding="utf-8")
    (dest / "README.md").write_text(_readme(version), encoding="utf-8")
    (dest / ".gitignore").write_text("__pycache__/\n*.egg-info/\n.venv/\ndist/\n", encoding="utf-8")
    return sorted(str(path.relative_to(dest)) for path in dest.rglob("*") if path.is_file())


def record_pin(copier_yml: Path, tag: str, sha: str) -> None:
    """Writes `tag: sha` in the `ci_pins` table of `copier.yml`: the satellite's commit at that
    release, which the template cites (a tag can move, a SHA cannot, [PINNED-ACTIONS])."""
    text = copier_yml.read_text(encoding="utf-8")
    match = PIN_TABLE.search(text)
    if match is None:
        raise ValueError("no `ci_pins:` table in copier.yml")
    pins = yaml.safe_load(match.group(0))["ci_pins"]["default"] or {}
    pins[tag] = sha
    rows = "".join(f'    "{key}": "{value}"\n' for key, value in sorted(pins.items()))
    head = match.group(0).split("  default:")[0]
    copier_yml.write_text(
        text[: match.start()] + f"{head}  default:\n{rows}" + text[match.end() :], encoding="utf-8"
    )


def _copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def _pyproject(version: str) -> str:
    dependencies = "".join(f'    "{dependency}",\n' for dependency in ENGINE_DEPENDENCIES)
    return f"""[project]
name = "ion-repo-ci"
version = "{version.removeprefix("v").replace("-rc.", "rc")}"
description = "The public CI workflows and charter engine of ion-repo (exported, never edited here)"
readme = "README.md"
license = {{ text = "MIT" }}
requires-python = ">=3.14"
dependencies = [
{dependencies}]

[project.urls]
Homepage = "https://github.com/{ORG_REPO}"

[project.scripts]
charter = "ion_repo.charter.cli:run"
# Its name before kiln 0.4.0, still called by adopted repos and older generated ones.
charte = "ion_repo.charter.cli:run"

[tool.hatch.build.targets.wheel]
packages = ["src/ion_repo"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
"""


def _readme(version: str) -> str:
    return f"""# ion-repo-ci

The reusable GitHub Actions workflows and the `charter` command that the repositories generated by
[ion-repo](https://github.com/antoine-tena/ion-repo) call in their CI, at `{version}`. ion-repo is
private; this repository is its public part, so that any repository (public, organisation, private)
can call them without a secret.

**Exported, never edited here**: the files come from ion-repo at each release
(`scripts/export_ci.py`), and a change made here is lost at the next one. Issues and changes:
ion-repo's.

```yaml
jobs:
  charter:
    uses: {ORG_REPO}/.github/workflows/charter.yml@<sha> # {version}
```

Licence: MIT.
"""
