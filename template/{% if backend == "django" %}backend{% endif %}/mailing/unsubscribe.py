"""The site's own `List-Unsubscribe`, set before the relay adds its own.

A relay such as Brevo adds a `List-Unsubscribe` to every mail that has none; a click on
"Unsubscribe" in a mail client then puts the address on the relay's blocklist, and no mail of the
site reaches that person any more, without the site knowing. A header already present is kept
by the relay (checked at Brevo): the site's own sends the click to the site.
"""

from urllib.parse import quote

from django.conf import settings
from django.core.mail import EmailMessage

UNSUBSCRIBE_HEADER = "List-Unsubscribe"
ONE_CLICK_HEADER = "List-Unsubscribe-Post"
ONE_CLICK_VALUE = "List-Unsubscribe=One-Click"
UNSUBSCRIBE_MAIL_SUBJECT = "Unsubscribe"


def add_site_unsubscribe(message: EmailMessage) -> None:
    """Mailto of the site and, when `MAIL_UNSUBSCRIBE_URL` is set, its one-click URL (RFC 8058)."""
    if UNSUBSCRIBE_HEADER in message.extra_headers:
        return
    mailto = f"mailto:{settings.MAIL_UNSUBSCRIBE_MAILTO}?subject={quote(UNSUBSCRIBE_MAIL_SUBJECT)}"
    if not settings.MAIL_UNSUBSCRIBE_URL:
        message.extra_headers[UNSUBSCRIBE_HEADER] = f"<{mailto}>"
        return
    message.extra_headers[UNSUBSCRIBE_HEADER] = f"<{settings.MAIL_UNSUBSCRIBE_URL}>, <{mailto}>"
    message.extra_headers[ONE_CLICK_HEADER] = ONE_CLICK_VALUE
