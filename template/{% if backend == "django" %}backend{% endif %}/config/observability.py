"""Error reporting to Sentry or GlitchTip ([PERSONAL-DATA]).

Off while `SENTRY_DSN` is empty: the SDK is not initialised, no network call is made, nothing
leaves the machine. GlitchTip, self-hostable, speaks the same protocol as Sentry. When on, no
personal data is sent: not the user, the cookies, the authentication headers nor the request
body; errors are tied to the logs by `request_id`, never by a person.
"""

from typing import TYPE_CHECKING

import sentry_sdk

if TYPE_CHECKING:
    from sentry_sdk._types import Event, Hint

# Headers that carry a credential or a session: dropped, never sent.
SENSITIVE_HEADERS = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-csrftoken",
        "x-api-key",
    }
)
# What Sentry attaches to a request that could hold a person's data.
DROPPED_REQUEST_FIELDS = ("cookies", "data", "query_string")


def scrub_event(event: Event, hint: Hint) -> Event:
    """`before_send`: strips the user, cookies, credential headers and body of an event."""
    event.pop("user", None)
    request = event.get("request")
    if request is not None:
        for field in DROPPED_REQUEST_FIELDS:
            request.pop(field, None)
        headers = request.get("headers")
        if isinstance(headers, dict):
            for name in [name for name in headers if name.lower() in SENSITIVE_HEADERS]:
                del headers[name]
    return event


def init_error_tracking(
    *, dsn: str, environment: str, release: str, traces_sample_rate: float
) -> bool:
    """Starts the SDK when a DSN is set; with none, does nothing and says so (False)."""
    if not dsn:
        return False
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release,
        integrations=[DjangoIntegration()],
        send_default_pii=False,
        max_request_body_size="never",
        traces_sample_rate=traces_sample_rate,
        before_send=scrub_event,
        before_send_transaction=scrub_event,
    )
    return True
