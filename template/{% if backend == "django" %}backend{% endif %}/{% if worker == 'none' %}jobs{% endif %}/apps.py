from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class JobsConfig(AppConfig):
    name = "jobs"
    verbose_name = "Out-of-request work"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from jobs import mail_handler  # noqa: F401 (registers `mail.send`)

        # Each app declares its outbox handlers and reminders in its `jobs_handlers.py`, like
        # `admin.py`.
        autodiscover_modules("jobs_handlers")
