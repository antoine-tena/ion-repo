"""An artifact name may not hold a slash, a project's directory may (`app/api`)."""

import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS_DIR = Path(__file__).parents[1] / ".github" / "workflows"
PER_DIRECTORY_SUFFIX_BY_WORKFLOW = {
    "django.yml": "coverage",
    "maven.yml": "coverage",
    "pnpm.yml": "reports",
    "python.yml": "coverage",
}


@pytest.mark.parametrize(("workflow", "suffix"), PER_DIRECTORY_SUFFIX_BY_WORKFLOW.items())
def test_artifact_name_of_a_nested_directory_has_no_slash(
    tmp_path: Path, workflow: str, suffix: str
) -> None:
    jobs = yaml.safe_load((WORKFLOWS_DIR / workflow).read_text())["jobs"]
    steps = [step for job in jobs.values() for step in job["steps"]]
    upload = next(step for step in steps if "upload-artifact" in step.get("uses", ""))
    naming = next(step for step in steps if step.get("id") == "artifact")
    github_output = tmp_path / "github_output"

    subprocess.run(
        ["bash", "-e", "-c", naming["run"]],
        check=True,
        env={"DIRECTORY": "app/api", "GITHUB_OUTPUT": str(github_output)},
    )

    assert upload["with"]["name"] == "${{ steps.artifact.outputs.name }}"
    assert naming["env"] == {"DIRECTORY": "${{ inputs.directory }}"}
    assert github_output.read_text() == f"name=app-api-{suffix}\n"
    # A failed test run still publishes its report: the name must exist then too.
    assert naming["if"] == upload["if"]
