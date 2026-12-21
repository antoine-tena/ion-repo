"""Fuzzing of the Django Ninja API against its OpenAPI contract ([API-FUZZING])."""

import pytest
import schemathesis
from config.wsgi import application

schema = schemathesis.openapi.from_wsgi("/api/openapi.json", application)


@pytest.mark.django_db
@schema.parametrize()
def test_api_never_returns_500(case: schemathesis.Case) -> None:
    case.call_and_validate()
