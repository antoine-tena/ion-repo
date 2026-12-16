"""Test configuration shared by the whole backend."""

import pytest

QUARANTINE_RERUNS = 2
QUARANTINE_RERUN_DELAY_SECONDS = 1


@pytest.fixture(autouse=True, scope="session")
def _ensure_static_root(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Point STATIC_ROOT at an existing directory so WhiteNoise does not warn on requests."""
    import os

    if not os.environ.get("DJANGO_SETTINGS_MODULE"):
        return
    from django.conf import settings

    settings.STATIC_ROOT = tmp_path_factory.mktemp("staticfiles")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Reruns the tests marked `quarantine` (a known flaky test, fixed within a fortnight), and
    only those: any other failure is a failure. A test also marked `money` is never retried: a
    flaky test of money is fixed, not rerun until it passes. Reruns are listed by `-rR`."""
    for item in items:
        if item.get_closest_marker("quarantine") and not item.get_closest_marker("money"):
            item.add_marker(
                pytest.mark.flaky(
                    reruns=QUARANTINE_RERUNS, reruns_delay=QUARANTINE_RERUN_DELAY_SECONDS
                )
            )
