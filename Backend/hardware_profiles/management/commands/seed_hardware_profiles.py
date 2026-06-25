from django.core.management.base import BaseCommand

from hardware_profiles.models import HardwareProfile

BASE_PROFILES = [
    {"name": "2cpu-1gb", "vcpus": 2, "ram_mb": 1024},
    {"name": "2cpu-2gb", "vcpus": 2, "ram_mb": 2048},
    {"name": "2cpu-4gb", "vcpus": 2, "ram_mb": 4096},
    {"name": "4cpu-1gb", "vcpus": 4, "ram_mb": 1024},
    {"name": "4cpu-2gb", "vcpus": 4, "ram_mb": 2048},
    {"name": "4cpu-4gb", "vcpus": 4, "ram_mb": 4096},
]


class Command(BaseCommand):
    help = "Cria os 6 perfis-base do projeto (idempotente)"

    def handle(self, *args, **options):
        for data in BASE_PROFILES:
            obj, created = HardwareProfile.objects.get_or_create(
                name=data["name"],
                defaults={"vcpus": data["vcpus"], "ram_mb": data["ram_mb"]},
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Criado:  {obj.name}"))
            else:
                self.stdout.write(f"Pulado:  {obj.name} (já existe)")
