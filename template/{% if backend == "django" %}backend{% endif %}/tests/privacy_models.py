"""Tables and register that stand for a shop, to test the export and the erasure.

The models carry the app label `privacy`, which has no migration: the `sample_tables` fixture
creates their tables in the test database, the real one never sees them (`privacy.detect`
skips modules under `tests`). A test module that reads or writes them imports the fixture and
declares `pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("sample_tables")]`.
"""

from collections.abc import Iterator

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.db import connection, models
from pytest_django.plugin import DjangoDbBlocker

from privacy.account import register_account
from privacy.registry import Registry


class Customer(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone = models.CharField(max_length=30, blank=True)
    loyalty_points = models.IntegerField(default=0)

    class Meta:
        app_label = "privacy"


class Order(models.Model):
    # Protected: an account with an order cannot be deleted, the order is kept ten years.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reference = models.CharField(max_length=20)
    shipping_address = models.TextField(blank=True)
    note = models.TextField(blank=True)

    class Meta:
        app_label = "privacy"


class ContactMessage(models.Model):
    """Written without an account: found again by the e-mail address."""

    email = models.EmailField()
    body = models.TextField()

    class Meta:
        app_label = "privacy"


class Document(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    scan = models.FileField(upload_to="scans")

    class Meta:
        app_label = "privacy"


SAMPLE_MODELS = (Customer, Order, ContactMessage, Document)


@pytest.fixture(scope="session")
def sample_tables(django_db_setup: None, django_db_blocker: DjangoDbBlocker) -> Iterator[None]:
    """The sample tables, created outside any test transaction and dropped at the end."""
    with django_db_blocker.unblock():
        existing = set(connection.introspection.table_names())
        with connection.schema_editor() as editor:
            for model in SAMPLE_MODELS:
                if model._meta.db_table not in existing:
                    editor.create_model(model)
    yield
    # Each test module that imports the fixture gets its own copy of it: the first one to be
    # torn down drops the tables, the others find nothing left to drop.
    with django_db_blocker.unblock():
        existing = set(connection.introspection.table_names())
        with connection.schema_editor() as editor:
            for model in reversed(SAMPLE_MODELS):
                if model._meta.db_table in existing:
                    editor.delete_model(model)


def shop_registry() -> Registry:
    registry = Registry()
    register_account(registry)
    registry.register(
        Customer,
        owner="user",
        export=("phone",),
        anonymise={"phone": ""},
    )
    registry.register(
        Order,
        owner="user",
        export=("shipping_address", "note"),
        anonymise={"shipping_address": "", "note": ""},
        exempt={"reference": "accounting record kept ten years, no person in it"},
    )
    registry.register(ContactMessage, by_email="email", export=("email", "body"), delete_rows=True)
    registry.register(Document, owner="user", export=("scan",), anonymise={"scan": ""})
    return registry


ALICE_EMAIL = "alice@example.com"
BOB_EMAIL = "bob@example.com"


def create_alice() -> User:
    """A customer with a profile, two orders and a message written under another case."""
    user = get_user_model().objects.create_user(
        "alice", ALICE_EMAIL, first_name="Alice", last_name="Martin"
    )
    Customer.objects.create(user=user, phone="0600000001")
    Order.objects.create(
        user=user, reference="A-1", shipping_address="1 rue Haute", note="door code 42"
    )
    Order.objects.create(user=user, reference="A-2", shipping_address="1 rue Haute")
    ContactMessage.objects.create(email="ALICE@example.com", body="Where is my parcel?")
    return user


def create_bob() -> User:
    """Another customer, whose rows must never reach Alice's export nor suffer her erasure."""
    user = get_user_model().objects.create_user("bob", BOB_EMAIL)
    Customer.objects.create(user=user, phone="0600000002")
    Order.objects.create(user=user, reference="B-1", shipping_address="2 rue Basse")
    ContactMessage.objects.create(email=BOB_EMAIL, body="Hello from Bob")
    return user
