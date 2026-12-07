"""The handlers an Outbox event can name: one function per `event_type`.

A handler may run twice (at-least-once delivery): it is idempotent, and passes an idempotency key
to a third-party API that accepts one. It raises to ask for a retry; the row keeps the account.
"""

from collections.abc import Callable
from typing import Any

type Handler = Callable[[dict[str, Any]], None]

_HANDLERS: dict[str, Handler] = {}


class UnknownEventTypeError(LookupError):
    """No handler is registered under this event type."""


def handler(event_type: str) -> Callable[[Handler], Handler]:
    """Register the decorated function under `event_type` (a dotted name, `mail.send`)."""

    def register(function: Handler) -> Handler:
        if event_type in _HANDLERS and _HANDLERS[event_type] is not function:
            raise ValueError(f"Outbox handler already registered: {event_type}")
        _HANDLERS[event_type] = function
        return function

    return register


def handler_for(event_type: str) -> Handler:
    try:
        return _HANDLERS[event_type]
    except KeyError:
        raise UnknownEventTypeError(event_type) from None


def is_registered(event_type: str) -> bool:
    return event_type in _HANDLERS
