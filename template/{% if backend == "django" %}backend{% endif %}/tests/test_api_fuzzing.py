"""Fuzzing of the Django Ninja API from its OpenAPI contract ([API-FUZZING])."""

from typing import Any

import pytest
import schemathesis

from config.wsgi import application

schema = schemathesis.openapi.from_wsgi("/api/openapi.json", application)


@pytest.mark.django_db
@schema.parametrize()
def test_api_never_returns_500(case: schemathesis.Case[Any]) -> None:
    case.call_and_validate(checks=[schemathesis.checks.not_a_server_error])
