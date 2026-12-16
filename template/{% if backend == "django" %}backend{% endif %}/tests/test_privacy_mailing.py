import pytest
from django.contrib.auth import get_user_model

from mailing.models import BouncedAddress
from privacy.erase import erase_user
from privacy.export import export_user_data

pytestmark = pytest.mark.django_db


def test_the_bounced_address_of_a_person_is_exported_and_erased_with_them() -> None:
    user = get_user_model().objects.create_user("alice", "Alice@example.com")
    BouncedAddress.objects.create(email="alice@example.com", smtp_code=550)
    BouncedAddress.objects.create(email="bob@example.com", smtp_code=550)

    exported = export_user_data(user)["data"]
    erase_user(user)

    bounced = exported["mailing.BouncedAddress"]
    assert [(row["email"], row["smtp_code"]) for row in bounced] == [("alice@example.com", 550)]
    assert list(BouncedAddress.objects.values_list("email", flat=True)) == ["bob@example.com"]
