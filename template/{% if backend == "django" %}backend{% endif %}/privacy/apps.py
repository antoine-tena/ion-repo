from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class PrivacyConfig(AppConfig):
    name = "privacy"
    verbose_name = "Personal data"

    def ready(self) -> None:
        from privacy import checks  # noqa: F401 (registers the system check)
        from privacy.account import register_account
        from privacy.registry import registry

        register_account(registry)
        # Each app declares its personal models in its `privacy.py`, like `admin.py`.
        autodiscover_modules("privacy")
