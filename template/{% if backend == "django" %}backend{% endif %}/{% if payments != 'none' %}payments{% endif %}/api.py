"""HTTP endpoints for Stripe and HelloAsso payment webhooks ([VIEW-15])."""

from django.http import HttpRequest, HttpResponse
from ninja import Router, Schema, Status

from payments.webhooks import (
    HTTP_OK,
    dispatch_stripe_webhook,
    queue_helloasso_notification,
)

router = Router(tags=["payments"])


class DetailSchema(Schema):
    detail: str


class HelloAssoNotificationIn(Schema):
    """Unsigned HelloAsso notification: only the order reference in `metadata` is read."""

    metadata: dict[str, str | int | None] | None = None


# [PERMISSIONS]: public webhook endpoint; authenticity is checked via Stripe signature.
@router.post("/webhook/stripe/", auth=None)
def stripe_webhook(request: HttpRequest) -> HttpResponse:
    status = dispatch_stripe_webhook(
        request.body,
        request.META.get("HTTP_STRIPE_SIGNATURE", ""),
    )
    return HttpResponse(status=status)


# [PERMISSIONS]: public webhook endpoint; notification only triggers an authenticated API readback.
@router.post("/webhook/helloasso/", auth=None, response={HTTP_OK: DetailSchema})
def helloasso_webhook(
    request: HttpRequest, payload: HelloAssoNotificationIn
) -> Status[DetailSchema]:
    metadata = payload.metadata or {}
    reference = metadata.get("order_id") or metadata.get("reference")
    queue_helloasso_notification(reference)
    return Status(HTTP_OK, DetailSchema(detail="ok"))
