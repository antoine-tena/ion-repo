from datetime import UTC, datetime
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError

from privacy.registry import Registry
from privacy.retention import erase_inactive_users, inactive_users
from tests.privacy_models import (
    Order,
    create_alice,
    create_bob,
    sample_tables,  # noqa: F401 (a fixture)
    shop_registry,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("sample_tables")]

CUTOFF = datetime(2026, 1, 1, tzinfo=UTC)
LONG_AGO = datetime(2024, 6, 1, tzinfo=UTC)
RECENT = datetime(2026, 6, 1, tzinfo=UTC)


@pytest.fixture
def registry() -> Registry:
    return shop_registry()


def _seen(user: User, *, last_login: datetime | None, joined: datetime) -> None:
    get_user_model().objects.filter(pk=user.pk).update(last_login=last_login, date_joined=joined)


def test_only_the_accounts_not_seen_since_the_cutoff_are_listed() -> None:
    alice, bob = create_alice(), create_bob()
    _seen(alice, last_login=LONG_AGO, joined=LONG_AGO)
    _seen(bob, last_login=RECENT, joined=LONG_AGO)

    assert inactive_users(last_seen_before=CUTOFF) == [alice.pk]


def test_an_account_never_logged_in_counts_from_its_creation() -> None:
    alice, bob = create_alice(), create_bob()
    _seen(alice, last_login=None, joined=LONG_AGO)
    _seen(bob, last_login=None, joined=RECENT)

    assert inactive_users(last_seen_before=CUTOFF) == [alice.pk]


def test_inactive_accounts_are_erased_and_active_ones_kept(registry: Registry) -> None:
    alice, bob = create_alice(), create_bob()
    _seen(alice, last_login=LONG_AGO, joined=LONG_AGO)
    _seen(bob, last_login=RECENT, joined=LONG_AGO)

    report = erase_inactive_users(last_seen_before=CUTOFF, registry=registry)

    assert report.erased_ids == [alice.pk]
    assert get_user_model().objects.get(pk=alice.pk).email == f"erased-{alice.pk}@erased.invalid"
    assert get_user_model().objects.get(pk=bob.pk).email == "bob@example.com"
    assert Order.objects.get(reference="A-1").shipping_address == ""
    assert Order.objects.get(reference="B-1").shipping_address == "2 rue Basse"


def test_an_account_already_erased_is_not_erased_again(registry: Registry) -> None:
    alice = create_alice()
    _seen(alice, last_login=LONG_AGO, joined=LONG_AGO)
    erase_inactive_users(last_seen_before=CUTOFF, registry=registry)

    assert erase_inactive_users(last_seen_before=CUTOFF, registry=registry).erased_ids == []


def test_a_dry_run_changes_nothing(registry: Registry) -> None:
    alice = create_alice()
    _seen(alice, last_login=LONG_AGO, joined=LONG_AGO)

    report = erase_inactive_users(last_seen_before=CUTOFF, dry_run=True, registry=registry)

    assert report.erased_ids == [alice.pk]
    assert get_user_model().objects.get(pk=alice.pk).email == "alice@example.com"


def test_an_administrator_is_reported_blocked_and_the_others_still_go(
    registry: Registry,
) -> None:
    alice, bob = create_alice(), create_bob()
    _seen(alice, last_login=LONG_AGO, joined=LONG_AGO)
    _seen(bob, last_login=LONG_AGO, joined=LONG_AGO)
    get_user_model().objects.filter(pk=alice.pk).update(is_staff=True)

    report = erase_inactive_users(last_seen_before=CUTOFF, registry=registry)

    assert (report.erased_ids, report.blocked_ids) == ([bob.pk], [alice.pk])
    assert get_user_model().objects.get(pk=alice.pk).email == "alice@example.com"


def test_the_command_needs_a_retention_period() -> None:
    with pytest.raises(CommandError):
        call_command("erase_inactive_users")


def test_the_command_counts_without_naming_anyone() -> None:
    _seen(create_alice(), last_login=LONG_AGO, joined=LONG_AGO)
    out = StringIO()

    call_command("erase_inactive_users", older_than_days=30, dry_run=True, stdout=out)

    assert out.getvalue().strip() == "would erase 1, blocked 0"
