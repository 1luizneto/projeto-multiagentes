import sys

from django.apps import AppConfig
from django.db.models.signals import post_migrate


def seed_base_profiles(sender, **kwargs):
    from django.core.management import call_command

    call_command("seed_hardware_profiles")


class HardwareProfilesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "hardware_profiles"

    def ready(self):
        if "pytest" in sys.modules:
            return
        post_migrate.connect(seed_base_profiles, sender=self)
