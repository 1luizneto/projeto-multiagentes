import uuid
from typing import Any
from django.db.models import QuerySet

from benchmarks.models import ModelType, SlmModel


class SlmModelRepository:
    @staticmethod
    def get_all() -> QuerySet[SlmModel]:
        return SlmModel.objects.all()

    @staticmethod
    def get_by_id(model_id: uuid.UUID | str) -> SlmModel | None:
        return SlmModel.objects.filter(id=model_id).first()

    @staticmethod
    def get_by_name(name: str) -> SlmModel | None:
        return SlmModel.objects.filter(name=name).first()

    @staticmethod
    def get_by_type(model_type: ModelType | str) -> QuerySet[SlmModel]:
        return SlmModel.objects.filter(model_type=model_type)

    @staticmethod
    def get_downloaded() -> QuerySet[SlmModel]:
        return SlmModel.objects.filter(is_downloaded=True)

    @staticmethod
    def save(instance: SlmModel) -> SlmModel:
        instance.save()
        return instance

    @staticmethod
    def update(instance: SlmModel, **fields: Any) -> SlmModel:
        for attribute, value in fields.items():
            setattr(instance, attribute, value)
        instance.save()
        return instance

    @staticmethod
    def delete(instance: SlmModel) -> None:
        instance.delete()