"""[PERSONAL-DATA]: a personal field with no export and no erasure is caught."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import models
from django.test.utils import isolate_apps

from privacy.checks import personal_field_errors
from privacy.detect import personal_fields, project_models, uncovered_fields
from privacy.registry import Registry
from privacy.registry import registry as project_registry
from tests.privacy_models import Customer, Order, shop_registry


def test_every_personal_field_of_the_project_is_settled() -> None:
    """Fails when a model gets a personal field with no line in the `privacy.py` of its app."""
    assert uncovered_fields(project_registry) == []


@pytest.mark.django_db  # a JSON column's check asks the database what it supports
def test_the_system_check_passes_on_the_project() -> None:
    call_command("check")


def test_the_shop_registry_settles_the_shop() -> None:
    assert uncovered_fields(shop_registry(), [Customer, Order]) == []


def test_a_model_never_registered_is_named_field_by_field() -> None:
    assert uncovered_fields(Registry(), [Customer]) == ["privacy.Customer.phone"]


def test_a_field_left_out_of_the_register_is_named() -> None:
    registry = Registry()
    registry.register(
        Order,
        owner="user",
        export=("shipping_address",),
        anonymise={"shipping_address": ""},
        exempt={"reference": "no person in it"},
    )

    assert uncovered_fields(registry, [Order]) == ["privacy.Order.note"]


def test_a_field_exported_but_never_erased_is_named() -> None:
    registry = Registry()
    registry.register(Customer, owner="user", export=("phone",))

    assert uncovered_fields(registry, [Customer]) == ["privacy.Customer.phone"]


def test_a_field_erased_but_never_exported_is_named() -> None:
    registry = Registry()
    registry.register(Customer, owner="user", anonymise={"phone": ""})

    assert uncovered_fields(registry, [Customer]) == ["privacy.Customer.phone"]


def test_an_exempt_field_with_its_reason_is_settled() -> None:
    registry = Registry()
    registry.register(Customer, owner="user", exempt={"phone": "the shop's own line"})

    assert uncovered_fields(registry, [Customer]) == []


@isolate_apps("privacy")
def test_a_new_personal_field_is_caught_by_its_shape() -> None:
    class Newsletter(models.Model):
        user = models.ForeignKey(get_user_model(), on_delete=models.CASCADE)
        birth_date = models.DateField()
        reader_email = models.EmailField()
        views = models.IntegerField()

        class Meta:
            app_label = "privacy"

    assert uncovered_fields(Registry(), [Newsletter]) == [
        "privacy.Newsletter.birth_date",
        "privacy.Newsletter.reader_email",
    ]


@isolate_apps("privacy")
def test_a_text_column_is_personal_only_on_a_model_tied_to_an_account() -> None:
    class Page(models.Model):
        body = models.TextField()

        class Meta:
            app_label = "privacy"

    class Comment(models.Model):
        user = models.ForeignKey(get_user_model(), on_delete=models.CASCADE)
        body = models.TextField()

        class Meta:
            app_label = "privacy"

    assert set(personal_fields([Page, Comment])) == {"privacy.Comment.body"}


def test_the_check_reports_each_unsettled_field_as_an_error() -> None:
    errors = personal_field_errors(Registry(), [Customer])

    assert [error.id for error in errors] == ["privacy.E001"]
    assert "privacy.Customer.phone" in errors[0].msg
    assert "privacy.py" in (errors[0].hint or "")


def test_the_models_of_the_tests_are_never_read_as_the_project() -> None:
    assert all(not model.__module__.startswith("tests.") for model in project_models())


@pytest.mark.parametrize(
    "arguments",
    [
        {"owner": "user", "export": ("nothing",)},
        {"owner": "user", "anonymise": {"nothing": ""}},
        {"owner": "user", "exempt": {"nothing": "reason"}},
        {"owner": "user", "exempt": {"phone": ""}},
        {},
        {"owner": "user", "by_email": "phone"},
    ],
)
def test_a_wrong_declaration_is_refused_at_registration(arguments: dict[str, object]) -> None:
    with pytest.raises(ImproperlyConfigured):
        Registry().register(Customer, **arguments)  # type: ignore[arg-type]


def test_a_second_declaration_adds_to_the_first() -> None:
    registry = Registry()
    registry.register(Customer, owner="user", export=("phone",))
    registry.register(Customer, owner="user", anonymise={"phone": ""})

    assert uncovered_fields(registry, [Customer]) == []


def test_a_model_cannot_change_owner_between_declarations() -> None:
    registry = Registry()
    registry.register(Customer, owner="user", export=("phone",))

    with pytest.raises(ImproperlyConfigured):
        registry.register(Customer, by_email="phone")


@isolate_apps("privacy")
def test_a_model_too_far_from_the_account_is_not_read_as_tied_to_it() -> None:
    class Near(models.Model):
        user = models.ForeignKey(get_user_model(), on_delete=models.CASCADE)

        class Meta:
            app_label = "privacy"

    class Middle(models.Model):
        near = models.ForeignKey(Near, on_delete=models.CASCADE)

        class Meta:
            app_label = "privacy"

    class Far(models.Model):
        middle = models.ForeignKey(Middle, on_delete=models.CASCADE)
        body = models.TextField()

        class Meta:
            app_label = "privacy"

    class TooFar(models.Model):
        far = models.ForeignKey(Far, on_delete=models.CASCADE)
        body = models.TextField()

        class Meta:
            app_label = "privacy"

    assert set(personal_fields([Far, TooFar])) == {"privacy.Far.body"}
