from pathlib import Path

import pytest
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.files.base import ContentFile
from django.db.models import ProtectedError
from django.test import Client
from django.test.utils import override_settings
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

from privacy.erase import ErasureBlockedError, erase_user
from privacy.registry import Registry
from tests.privacy_models import (
    ALICE_EMAIL,
    BOB_EMAIL,
    ContactMessage,
    Customer,
    Document,
    Order,
    create_alice,
    create_bob,
    sample_tables,  # noqa: F401 (a fixture)
    shop_registry,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("sample_tables")]


@pytest.fixture
def registry() -> Registry:
    return shop_registry()


@pytest.fixture
def alice() -> User:
    return create_alice()


def test_deleting_an_account_with_an_order_fails(alice: User) -> None:
    """The failure the erasure avoids: the order protects its user."""
    with pytest.raises(ProtectedError):
        alice.delete()


def test_the_erasure_keeps_the_order_and_anonymises_its_user(
    registry: Registry, alice: User
) -> None:
    erase_user(alice, registry=registry)

    order = Order.objects.get(reference="A-1")
    assert order.user.pk == alice.pk
    assert order.shipping_address == ""
    assert order.note == ""
    account = get_user_model().objects.get(pk=alice.pk)
    assert account.email == f"erased-{alice.pk}@erased.invalid"
    assert account.username == f"erased-{alice.pk}"
    assert (account.first_name, account.last_name) == ("", "")
    assert account.is_active is False
    assert account.has_usable_password() is False
    assert Order.objects.filter(user=alice).count() == 2
    assert Customer.objects.get(user=alice).phone == ""


def test_rows_found_by_email_are_deleted_whatever_the_case(registry: Registry, alice: User) -> None:
    erase_user(alice, registry=registry)

    assert ContactMessage.objects.count() == 0


def test_nothing_of_another_person_is_touched(registry: Registry, alice: User) -> None:
    bob = create_bob()

    erase_user(alice, registry=registry)

    account = get_user_model().objects.get(pk=bob.pk)
    assert (account.username, account.email, account.is_active) == ("bob", BOB_EMAIL, True)
    assert Order.objects.get(user=bob).shipping_address == "2 rue Basse"
    assert Customer.objects.get(user=bob).phone == "0600000002"
    assert list(ContactMessage.objects.values_list("email", flat=True)) == [BOB_EMAIL]


def test_the_two_accounts_erased_do_not_collide(registry: Registry, alice: User) -> None:
    bob = create_bob()

    erase_user(alice, registry=registry)
    erase_user(bob, registry=registry)

    emails = get_user_model().objects.order_by("pk").values_list("email", flat=True)
    assert list(emails) == [f"erased-{alice.pk}@erased.invalid", f"erased-{bob.pk}@erased.invalid"]


def test_erasing_twice_is_harmless(registry: Registry, alice: User) -> None:
    erase_user(alice, registry=registry)
    erase_user(alice, registry=registry)

    assert get_user_model().objects.get(pk=alice.pk).is_active is False


def test_the_sessions_of_the_person_end_and_only_theirs(registry: Registry, alice: User) -> None:
    alice_client = Client()
    alice_client.force_login(alice)
    bob_client = Client()
    bob_client.force_login(create_bob())
    assert Session.objects.count() == 2

    erase_user(alice, registry=registry)

    assert [session.get_decoded()[SESSION_KEY] for session in Session.objects.all()] == [
        str(get_user_model().objects.get(username="bob").pk)
    ]


def test_an_uploaded_file_leaves_the_storage_once_the_erasure_commits(
    registry: Registry,
    alice: User,
    tmp_path: Path,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    with override_settings(MEDIA_ROOT=tmp_path):
        document = Document(user=alice)
        document.scan.save("passport.pdf", ContentFile(b"scan"))
        stored = Path(document.scan.path)
        assert stored.exists()

        with django_capture_on_commit_callbacks(execute=True):
            erase_user(alice, registry=registry)

        assert not stored.exists()
        assert Document.objects.get(pk=document.pk).scan.name == ""


def test_an_administrator_is_refused_and_nothing_changes(registry: Registry, alice: User) -> None:
    get_user_model().objects.filter(pk=alice.pk).update(is_staff=True)

    with pytest.raises(ErasureBlockedError) as refused:
        erase_user(alice, registry=registry)

    assert "administration rights" in refused.value.reasons[0]
    assert get_user_model().objects.get(pk=alice.pk).email == ALICE_EMAIL
    assert Order.objects.get(reference="A-1").shipping_address == "1 rue Haute"
    assert ContactMessage.objects.count() == 1
