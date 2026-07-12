import json
import pytest
from unittest.mock import MagicMock, patch
from django.core.exceptions import ValidationError

from benchmarks.models import (
    BenchmarkConfig,
    ExecutionStatus,
    FileFormat,
    GenerationParameters,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import (
    AnalyticsService,
    ConfigurationExporter,
    ConfigurationImporter,
)


@pytest.fixture
def base_benchmark_with_relations(db):
    params = GenerationParameters.objects.create(temperature=0.5)
    benchmark = BenchmarkConfig.objects.create(
        name="IO Test Bench", number_of_executions=5, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3", tag="latest", exact_version="sha256:12345", family = "ollama", size = "7B"
    )
    benchmark.slm_models.add(model)
    TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Teste", expected_response="Gabarito"
    )
    return benchmark


class TestAnalyticsService:
    def test_calculate_mean_time(self):
        times = [1.0, 2.0, 3.0, None, 0.0]
        assert AnalyticsService.calculate_mean_time(times) == 2.0
        assert AnalyticsService.calculate_mean_time([]) == 0.0

    def test_calculate_standard_deviation(self):
        values = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
        # Desvio padrão populacional/amostral validado via statistics
        std_dev = AnalyticsService.calculate_standard_deviation(values)
        assert std_dev == 2.1381
        assert AnalyticsService.calculate_standard_deviation([1.0]) == 0.0

    def test_calculate_confidence_interval(self):
        values = [10.0, 12.0, 11.0, 10.5, 11.5]
        # z-score 1.96 padrão
        ci = AnalyticsService.calculate_confidence_interval(values)
        assert "lower_bound" in ci
        assert "upper_bound" in ci
        assert "margin_of_error" in ci
        assert ci["margin_of_error"] > 0

    def test_jaccard_similarity(self):
        generated = "O rato roeu a roupa"
        expected = "O rato roeu"
        # gen: {'o', 'rato', 'roeu', 'a', 'roupa'} (5)
        # exp: {'o', 'rato', 'roeu'} (3)
        # intersection: 3, union: 5 -> 3/5 = 0.6
        result = AnalyticsService.analyze_response_quality(generated, expected)
        assert result["jaccard_similarity"] == 0.6
        assert result["contains_expected"] is True
        assert result["exact_match"] is False

    def test_calculate_statistics_with_mocked_executions(self):
        exec1 = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=1.0,
            generated_tokens=10,
        )
        exec2 = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=2.0,
            generated_tokens=20,
        )
        exec3 = MagicMock(
            status=ExecutionStatus.FAILED,
            response_time=None,
            generated_tokens=None,
        )

        stats = AnalyticsService.calculate_statistics([exec1, exec2, exec3])
        
        assert stats["sample_size"] == 3
        assert stats["successful_executions"] == 2
        assert stats["latency_seconds"]["mean"] == 1.5
        assert stats["throughput_tps"]["mean"] == 10.0  # (10/1 + 20/2) / 2
        assert stats["latency_seconds"]["p95"] == 2.0


@pytest.mark.django_db
class TestConfigurationExporter:
    def test_export_to_json(self, base_benchmark_with_relations):
        json_str = ConfigurationExporter.export_to_json(base_benchmark_with_relations)
        data = json.loads(json_str)
        
        assert data["benchmark_name"] == "IO Test Bench"
        assert len(data["models"]) == 1
        assert data["models"][0]["name"] == "llama3"
        assert data["generation_parameters"]["temperature"] == 0.5
        assert data["prompts"][0]["type"] == "TEXT"

    def test_generate_snapshot(self, base_benchmark_with_relations):
        snapshot = ConfigurationExporter.generate_snapshot(
            base_benchmark_with_relations, FileFormat.JSON
        )
        assert snapshot.checksum is not None
        assert base_benchmark_with_relations.snapshot == snapshot
        assert snapshot.validate_integrity() is True


@pytest.mark.django_db
class TestConfigurationImporter:
    @pytest.fixture
    def valid_import_payload(self):
        return {
            "benchmark_name": "Imported Bench",
            "number_of_executions": 10,
            "generation_parameters": {"temperature": 0.7, "num_ctx": 4096},
            "models": [
                {"name": "llama3", "tag": "latest", "exact_version": "sha256:12345"}
            ],
            "prompts": [
                {"label": "q1", "text": "Teste", "type": "TEXT"}
            ]
        }

    @patch("benchmarks.services.configuration_importer.ModelFactory")
    def test_successful_import(self, mock_factory_class, valid_import_payload):
        # Instanciar modelo real no banco para satisfazer validação de UUID do ManyToMany
        real_model = SlmModel.objects.create(
            name="llama3", tag="latest", exact_version="sha256:12345", family="ollama", size="7B"
        )
        
        mock_factory = mock_factory_class.return_value
        mock_factory.create_ollama_model.return_value = real_model

        importer = ConfigurationImporter()
        benchmark = importer.import_from_json(json.dumps(valid_import_payload))

        assert benchmark.name == "Imported Bench"
        assert benchmark.number_of_executions == 10
        assert benchmark.generation_parameters.temperature == 0.7
        assert benchmark.snapshot is not None

    @patch("benchmarks.services.configuration_importer.ModelFactory")
    def test_sha256_divergence_blocks_import(self, mock_factory_class, valid_import_payload):
        # Simulando que o modelo instalado localmente tem uma versão diferente da exigida no payload
        mock_factory = mock_factory_class.return_value
        mock_model = MagicMock(exact_version="sha256:DIFERENTE")
        mock_factory.create_ollama_model.return_value = mock_model

        importer = ConfigurationImporter()
        
        with pytest.raises(ValidationError) as exc_info:
            importer.import_from_json(json.dumps(valid_import_payload))
        
        assert "reprodutibilidade" in exc_info.value.message_dict
        assert "Divergência de hash SHA-256" in exc_info.value.message_dict["reprodutibilidade"][0]