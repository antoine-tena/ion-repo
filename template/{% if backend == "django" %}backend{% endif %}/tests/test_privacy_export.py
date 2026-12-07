import json

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User

from privacy.export import export_user_data, export_user_json
from privacy.registry import Registry
from tests.privacy_models import (
    ALICE_EMAIL,
    BOB_EMAIL,
    ContactMessage,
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


@pytest.fixture
def bob() -> User:
    return create_bob()


def test_the_export_holds_the_email_of_the_person(registry: Registry, alice: User) -> None:
    exported = export_user_data(alice, registry=registry)

    account = exported["data"]["auth.User"][0]
    assert account["email"] == ALICE_EMAIL
    assert account["username"] == "alice"
    assert account["first_name"] == "Alice"
    assert exported["user_id"] == alice.pk


def test_the_export_holds_only_the_rows_of_the_person(
    registry: Registry, alice: User, bob: User
) -> None:
    text = export_user_json(alice, registry=registry)

    data = json.loads(text)["data"]
    assert [row["shipping_address"] for row in data["privacy.Order"]] == ["1 rue Haute"] * 2
    assert [row["phone"] for row in data["privacy.Customer"]] == ["0600000001"]
    assert [row["body"] for row in data["privacy.ContactMessage"]] == ["Where is my parcel?"]
    for other in (BOB_EMAIL, "2 rue Basse", "0600000002", "Hello from Bob", "B-1"):
        assert other not in text


def test_only_the_registered_fields_leave(registry: Registry, alice: User) -> None:
    data = export_user_data(alice, registry=registry)["data"]

    order = data["privacy.Order"][0]
    assert set(order) == {"id", "shipping_address", "note"}
    assert order["note"] == "door code 42"
    assert "password" not in data["auth.User"][0]


def test_a_message_is_found_by_the_email_whatever_its_case(registry: Registry, alice: User) -> None:
    data = export_user_data(alice, registry=registry)["data"]

    assert data["privacy.ContactMessage"][0]["email"] == "ALICE@example.com"


def test_an_account_without_email_does_not_match_messages_without_email(
    registry: Registry,
) -> None:
    ContactMessage.objects.create(email="", body="from nobody")
    nobody = get_user_model().objects.create_user("nobody", "")

    data = export_user_data(nobody, registry=registry)["data"]

    assert "privacy.ContactMessage" not in data


def test_the_export_is_valid_json_with_dates_as_text(registry: Registry, alice: User) -> None:
    exported = json.loads(export_user_json(alice, registry=registry))

    assert exported["exported_at"].endswith("Z")
    assert exported["data"]["auth.User"][0]["date_joined"].endswith("Z")
