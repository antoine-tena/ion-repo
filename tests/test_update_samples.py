"""`ion repo update` lays no sample spec the project's own Vitest config would never run."""

from pathlib import Path

from ion_repo.frozen import unread_samples

UNIT = "frontend/test/unit/constants.spec.ts"
NUXT = "frontend/test/nuxt/app.nuxt.spec.ts"


def _vitest_config(root: Path, include: str) -> None:
    (root / "frontend").mkdir()
    (root / "frontend/vitest.config.ts").write_text(f"export default {{ include: {include} }}\n")


def test_a_config_of_the_project_gets_neither_sample(tmp_path: Path) -> None:
    _vitest_config(tmp_path, "['app/**/*.test.ts']")

    assert unread_samples(tmp_path) == [UNIT, NUXT]


def test_a_sample_whose_folder_the_config_reads_is_laid(tmp_path: Path) -> None:
    _vitest_config(tmp_path, "['test/unit/**/*.spec.ts']")

    assert unread_samples(tmp_path) == [NUXT]


def test_a_front_without_a_vitest_config_gets_both(tmp_path: Path) -> None:
    assert unread_samples(tmp_path) == []
