import pytest

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    SlmModel,
    TextPrompt,
)
from benchmarks.serializers import ExecutionSerializer
from hardware_profiles.models import HardwareProfile


@pytest.fixture
def execution_with_profile(db):
    params = GenerationParameters.objects.create(temperature=0.5)
    benchmark = BenchmarkConfig.objects.create(
        name="Serializer Test", number_of_executions=1, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3", tag="latest", exact_version="sha256:serializer1",
        model_type=ModelType.TEXT, family="ollama", size="7B",
    )
    profile = HardwareProfile.objects.create(name="serializer-profile", vcpus=2, ram_mb=2048)
    prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="oi")

    return Execution.objects.create(
        benchmark=benchmark,
        model=model,
        hardware_profile=profile,
        prompt=prompt,
        attempt_number=1,
        status=ExecutionStatus.COMPLETED,
    )


@pytest.mark.django_db
class TestExecutionSerializerHardwareProfile:
    def test_execution_serializer_includes_hardware_profile(self, execution_with_profile):
        data = ExecutionSerializer(execution_with_profile).data

        assert data["hardware_profile"] == execution_with_profile.hardware_profile_id
        assert data["hardware_profile_name"] == "serializer-profile"

    def test_execution_serializer_handles_null_profile(self, execution_with_profile):
        execution_with_profile.hardware_profile = None
        execution_with_profile.save()

        data = ExecutionSerializer(execution_with_profile).data

        assert data["hardware_profile"] is None
        assert data["hardware_profile_name"] is None


@pytest.mark.django_db
class TestExecutionSerializerColdStart:
    def test_execution_serializer_expoe_is_cold_start(self, execution_with_profile):
        """US-13b (US4): is_cold_start aparece no payload nos 3 valores
        possíveis — True, False e None (default)."""
        execution_with_profile.is_cold_start = None
        execution_with_profile.save()
        assert ExecutionSerializer(execution_with_profile).data["is_cold_start"] is None

        execution_with_profile.is_cold_start = True
        execution_with_profile.save()
        assert ExecutionSerializer(execution_with_profile).data["is_cold_start"] is True

        execution_with_profile.is_cold_start = False
        execution_with_profile.save()
        assert ExecutionSerializer(execution_with_profile).data["is_cold_start"] is False


@pytest.mark.django_db
class TestExecutionSerializerPeakRam:
    def test_execution_serializer_sem_sample_retorna_none(self, execution_with_profile):
        data = ExecutionSerializer(execution_with_profile).data
        assert "peak_ram_mb" in data
        assert data["peak_ram_mb"] is None

    def test_execution_serializer_com_sample_retorna_peak_ram(self, execution_with_profile):
        from ollama_metrics.models import ResourceUsageSample

        ResourceUsageSample.objects.create(
            execution_id=str(execution_with_profile.id),
            model_name="llama3",
            peak_ram_mb=1440.5,
        )
        data = ExecutionSerializer(execution_with_profile).data
        assert data["peak_ram_mb"] == 1440.5

    def test_execution_list_serializer_prefetch_peak_ram(self, execution_with_profile):
        from ollama_metrics.models import ResourceUsageSample

        ResourceUsageSample.objects.create(
            execution_id=str(execution_with_profile.id),
            model_name="llama3",
            peak_ram_mb=1438.0,
        )
        data = ExecutionSerializer([execution_with_profile], many=True).data
        assert len(data) == 1
        assert data[0]["peak_ram_mb"] == 1438.0

