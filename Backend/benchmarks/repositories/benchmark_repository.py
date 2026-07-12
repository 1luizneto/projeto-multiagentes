import datetime
import uuid
from typing import Any
from django.db.models import QuerySet

from benchmarks.models import BenchmarkConfig


class BenchmarkRepository:
    @staticmethod
    def get_all() -> QuerySet[BenchmarkConfig]:
        return BenchmarkConfig.objects.all()

    @staticmethod
    def get_by_id(benchmark_id: uuid.UUID | str) -> BenchmarkConfig | None:
        return BenchmarkConfig.objects.filter(id=benchmark_id).first()

    @staticmethod
    def get_by_name(name: str) -> BenchmarkConfig | None:
        return BenchmarkConfig.objects.filter(name=name).first()

    @staticmethod
    def get_active() -> QuerySet[BenchmarkConfig]:
        return BenchmarkConfig.objects.filter(is_active=True)

    @staticmethod
    def get_by_date_range(
        start_date: datetime.datetime, end_date: datetime.datetime
    ) -> QuerySet[BenchmarkConfig]:
        return BenchmarkConfig.objects.filter(
            created_at__range=(start_date, end_date)
        )

    @staticmethod
    def get_latest(limit: int = 10) -> QuerySet[BenchmarkConfig]:
        return BenchmarkConfig.objects.order_by("-created_at")[:limit]

    @staticmethod
    def save(instance: BenchmarkConfig) -> BenchmarkConfig:
        instance.save()
        return instance

    @staticmethod
    def update(instance: BenchmarkConfig, **fields: Any) -> BenchmarkConfig:
        for attribute, value in fields.items():
            setattr(instance, attribute, value)
        instance.save()
        return instance

    @staticmethod
    def delete(instance: BenchmarkConfig) -> None:
        instance.delete()