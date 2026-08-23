import json
import pytest
from unittest.mock import MagicMock, patch
from django.core.exceptions import ValidationError

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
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
from ollama_metrics.models import ResourceUsageSample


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
        # US-13b: is_cold_start=False explícito -> ambas contam como warm na
        # amostra de latência/throughput (sem isso, um MagicMock sem
        # is_cold_start configurado não é `is False`, e ficaria de fora).
        exec1 = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=1.0,
            generated_tokens=10,
            is_cold_start=False,
        )
        exec2 = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=2.0,
            generated_tokens=20,
            is_cold_start=False,
        )
        exec3 = MagicMock(
            status=ExecutionStatus.FAILED,
            response_time=None,
            generated_tokens=None,
            is_cold_start=None,
        )

        stats = AnalyticsService.calculate_statistics([exec1, exec2, exec3])

        assert stats["sample_size"] == 3
        assert stats["successful_executions"] == 2
        assert stats["latency_seconds"]["mean"] == 1.5
        assert stats["throughput_tps"]["mean"] == 10.0  # (10/1 + 20/2) / 2
        assert stats["latency_seconds"]["p95"] == 2.0
        assert stats["cold_start_count"] == 0
        assert stats["warm_sample_size"] == 2
        assert stats["has_sufficient_warm_samples"] is True

    def test_mann_whitney_u_amostras_claramente_diferentes(self):
        """020b (US1, T004, FR-001/FR-002): duas amostras completamente
        separadas (todo A < todo B) -> U mínimo possível, p-valor baixo,
        significativo. Valores conferidos à mão (research.md item 1)."""
        times_a = [1.0, 2.0, 3.0, 4.0, 5.0]
        times_b = [10.0, 11.0, 12.0, 13.0, 14.0]

        result = AnalyticsService.mann_whitney_u(times_a, times_b)

        assert result["statistic"] == 0.0
        assert result["p_value"] < 0.05
        assert result["significant"] is True
        assert result["effect_size"] == 1.0  # separação máxima

    def test_mann_whitney_u_amostras_identicas_nao_significativo(self):
        """020b (US1, T005, FR-001/FR-002): duas amostras idênticas -> sem
        diferença nenhuma, p-valor máximo (1.0), não significativo, efeito
        zero. Valores conferidos à mão (research.md item 1)."""
        times_a = [1.0, 2.0, 3.0, 4.0, 5.0]
        times_b = [1.0, 2.0, 3.0, 4.0, 5.0]

        result = AnalyticsService.mann_whitney_u(times_a, times_b)

        assert result["statistic"] == 12.5
        assert result["p_value"] == 1.0
        assert result["significant"] is False
        assert result["effect_size"] == 0.0

    def test_mann_whitney_u_effect_size_distingue_diferenca_grande_de_pequena(self):
        """020b (US2, T011, FR-003): duas amostras totalmente separadas
        (diferença "grande") têm |effect_size| maior do que duas amostras
        parcialmente sobrepostas (diferença "pequena"), mesmo as duas sendo
        estatisticamente significativas — p-valor sozinho não distingue
        isso, é exatamente o que o tamanho de efeito resolve."""
        # Diferença grande: separação total (mesmo caso de T004).
        grande = AnalyticsService.mann_whitney_u(
            [1.0, 2.0, 3.0, 4.0, 5.0], [10.0, 11.0, 12.0, 13.0, 14.0]
        )
        # Diferença pequena: sobreposição parcial (metade dos valores de A
        # coincide com os menores de B) — ainda significativo, mas menos.
        # Valores conferidos à mão (research.md item 1): U=12.5, effect_size=0.75.
        pequena = AnalyticsService.mann_whitney_u(
            [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
            [6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
        )

        assert grande["significant"] is True
        assert pequena["significant"] is True
        assert abs(grande["effect_size"]) > abs(pequena["effect_size"])
        assert grande["effect_size"] == 1.0
        assert pequena["effect_size"] == 0.75

    def test_get_warm_latencies_filtra_completed_e_warm(self):
        """020b (Foundational, T002): só tempos de execuções COMPLETED e
        warm (não-cold-start) entram — mesmo filtro que calculate_statistics
        já aplicava, agora reaproveitável isoladamente."""
        warm = MagicMock(status=ExecutionStatus.COMPLETED, is_cold_start=False, response_time=1.5)
        cold = MagicMock(status=ExecutionStatus.COMPLETED, is_cold_start=True, response_time=9.0)
        failed = MagicMock(status=ExecutionStatus.FAILED, is_cold_start=None, response_time=None)

        times = AnalyticsService.get_warm_latencies([warm, cold, failed])

        assert times == [1.5]

    def test_group_executions_by_cell(self):
        """020a (US1, T004/FR-004): agrupa execuções pela chave (model_id,
        hardware_profile_id, prompt_id) — a definição de "célula" usada
        desde a US-10 (matriz modelos x perfis x prompts)."""
        e1 = MagicMock(model_id="model-a", hardware_profile_id=1, prompt_id="prompt-1")
        e2 = MagicMock(model_id="model-a", hardware_profile_id=1, prompt_id="prompt-1")
        e3 = MagicMock(model_id="model-b", hardware_profile_id=1, prompt_id="prompt-1")
        e4 = MagicMock(model_id="model-a", hardware_profile_id=2, prompt_id="prompt-1")

        groups = AnalyticsService.group_executions_by_cell([e1, e2, e3, e4])

        assert len(groups) == 3
        assert groups[("model-a", 1, "prompt-1")] == [e1, e2]
        assert groups[("model-b", 1, "prompt-1")] == [e3]
        assert groups[("model-a", 2, "prompt-1")] == [e4]

    def test_group_executions_by_model_hardware(self):
        """020c (Foundational, T002): agrupa execuções pela chave (model_id,
        hardware_profile_id) — mais ampla que a "célula" de US-20a
        (group_executions_by_cell), que inclui prompt_id. Execuções de
        prompts e repetições diferentes da mesma combinação modelo x perfil
        caem na mesma chave."""
        e1 = MagicMock(model_id="model-a", hardware_profile_id=1, prompt_id="prompt-1")
        e2 = MagicMock(model_id="model-a", hardware_profile_id=1, prompt_id="prompt-2")
        e3 = MagicMock(model_id="model-a", hardware_profile_id=1, prompt_id="prompt-1")
        e4 = MagicMock(model_id="model-b", hardware_profile_id=1, prompt_id="prompt-1")
        e5 = MagicMock(model_id="model-a", hardware_profile_id=2, prompt_id="prompt-1")

        groups = AnalyticsService.group_executions_by_model_hardware([e1, e2, e3, e4, e5])

        assert len(groups) == 3
        assert groups[("model-a", 1)] == [e1, e2, e3]
        assert groups[("model-b", 1)] == [e4]
        assert groups[("model-a", 2)] == [e5]

    def test_calculate_statistics_calcula_mediana_e_iqr(self):
        """020a (Foundational, FR-001/FR-002): mediana e IQR passam a existir
        no bloco latency_seconds, calculados só sobre a amostra warm."""
        executions = [
            MagicMock(
                status=ExecutionStatus.COMPLETED,
                response_time=t,
                generated_tokens=10,
                is_cold_start=False,
            )
            for t in (1.0, 2.0, 3.0, 4.0, 5.0)
        ]

        stats = AnalyticsService.calculate_statistics(executions)

        assert stats["latency_seconds"]["median"] == 3.0
        assert stats["latency_seconds"]["q1"] == 1.5
        assert stats["latency_seconds"]["q3"] == 4.5
        assert stats["latency_seconds"]["iqr"] == 3.0

    def test_calculate_statistics_mediana_com_uma_unica_amostra_warm(self):
        """020a (Convergence T017, Edge Case spec.md): com só 1 execução
        warm, mediana/Q1/Q3 caem no próprio valor único, IQR fica 0 — não é
        erro, só amostra pequena demais pra ter dispersão."""
        unica = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=2.5,
            generated_tokens=10,
            is_cold_start=False,
        )

        stats = AnalyticsService.calculate_statistics([unica])

        latency = stats["latency_seconds"]
        assert latency["median"] == 2.5
        assert latency["q1"] == 2.5
        assert latency["q3"] == 2.5
        assert latency["iqr"] == 0.0

    def test_calculate_statistics_exclui_cold_start_da_latencia(self):
        """US-13b (US2): a execução de cold start (bem mais lenta) não deve
        contaminar mean/p95 da amostra de latência — só as warm entram."""
        cold = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=10.0,
            generated_tokens=10,
            is_cold_start=True,
        )
        warm_1 = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=1.0,
            generated_tokens=10,
            is_cold_start=False,
        )
        warm_2 = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=1.2,
            generated_tokens=12,
            is_cold_start=False,
        )

        stats = AnalyticsService.calculate_statistics([cold, warm_1, warm_2])

        # Sucesso continua contando as 3 (cold + warm) — só a latência exclui.
        assert stats["successful_executions"] == 3
        assert stats["cold_start_count"] == 1
        assert stats["warm_sample_size"] == 2
        assert stats["has_sufficient_warm_samples"] is True
        # Se a cold (10s) entrasse na média, "mean" seria bem maior que 1.1.
        assert stats["latency_seconds"]["mean"] == 1.1
        assert stats["latency_seconds"]["max"] == 1.2
        assert stats["latency_seconds"]["p95"] == 1.2

    def test_calculate_statistics_sinaliza_amostra_warm_insuficiente(self):
        """US-13b (US2, FR-008): célula com N=1 — a única execução é cold
        start; não há amostra warm nenhuma, e isso precisa ficar explícito
        em vez de latency_seconds aparecer zerado como se fosse real."""
        cold_only = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=8.5,
            generated_tokens=15,
            is_cold_start=True,
        )

        stats = AnalyticsService.calculate_statistics([cold_only])

        assert stats["successful_executions"] == 1
        assert stats["cold_start_count"] == 1
        assert stats["warm_sample_size"] == 0
        assert stats["has_sufficient_warm_samples"] is False
        # latency_seconds continua presente na resposta (não quebra o
        # formato), mas zerado — has_sufficient_warm_samples é quem avisa
        # que isso não é uma medição real.
        assert stats["latency_seconds"]["mean"] == 0.0

    def test_success_rate_continua_incluindo_cold_start(self):
        """US-13b (US2): regressão explícita — sucesso/falha é uma dimensão
        independente de cold/warm; uma célula cuja única execução foi cold
        start continua contando como 100% de sucesso (só a AMOSTRA DE
        LATÊNCIA exclui cold start, não a taxa de sucesso)."""
        cold = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=9.0,
            generated_tokens=10,
            is_cold_start=True,
        )
        warm = MagicMock(
            status=ExecutionStatus.COMPLETED,
            response_time=1.0,
            generated_tokens=10,
            is_cold_start=False,
        )

        stats = AnalyticsService.calculate_statistics([cold, warm])

        # As 2 contam como sucesso (cold + warm) -> 100%, não 50%.
        assert stats["successful_executions"] == 2
        assert stats["sample_size"] == 2
        assert stats["success_rate"] == 100.0
        # Só a amostra de latência exclui a cold.
        assert stats["warm_sample_size"] == 1
        assert stats["cold_start_count"] == 1


@pytest.mark.django_db
class TestAggregateResourceUsage:
    """T019 (US-21/US4): AnalyticsService.aggregate_resource_usage."""

    def test_agrega_pico_de_ram_e_media_de_cpu(self):
        ResourceUsageSample.objects.create(
            execution_id="exec-1", peak_ram_mb=1000.0, avg_cpu_percent=40.0,
            sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
        )
        ResourceUsageSample.objects.create(
            execution_id="exec-2", peak_ram_mb=1800.0, avg_cpu_percent=60.0,
            sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
        )

        result = AnalyticsService.aggregate_resource_usage(["exec-1", "exec-2"])

        assert result["available"] is True
        assert result["peak_ram_mb"] == 1800.0  # max, não média
        assert result["avg_cpu_percent"] == 50.0  # média das médias

    def test_agrega_clock_temperatura_e_throttling(self):
        ResourceUsageSample.objects.create(
            execution_id="exec-1", peak_ram_mb=1000.0, avg_cpu_percent=40.0,
            avg_cpu_freq_mhz=2400.0, avg_temperature_celsius=60.0,
            throttling_suspected=False,
            sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
        )
        ResourceUsageSample.objects.create(
            execution_id="exec-2", peak_ram_mb=1200.0, avg_cpu_percent=45.0,
            avg_cpu_freq_mhz=2000.0, avg_temperature_celsius=70.0,
            throttling_suspected=True,
            sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
        )

        result = AnalyticsService.aggregate_resource_usage(["exec-1", "exec-2"])

        assert result["avg_cpu_freq_mhz"] == 2200.0
        assert result["avg_temperature_celsius"] == 65.0
        # Qualquer amostra com throttling suspeito -> sinaliza no agregado.
        assert result["throttling_suspected"] is True

    def test_retorna_available_false_quando_nao_ha_amostra(self):
        result = AnalyticsService.aggregate_resource_usage(["exec-inexistente"])
        assert result == {"available": False}

    def test_retorna_available_false_quando_todas_sao_unavailable(self):
        ResourceUsageSample.objects.create(
            execution_id="exec-1",
            sampling_method=ResourceUsageSample.SamplingMethod.UNAVAILABLE,
        )

        result = AnalyticsService.aggregate_resource_usage(["exec-1"])

        assert result == {"available": False}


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
    def test_import_aceita_numero_execucoes_par_ou_abaixo_do_minimo(
        self, mock_factory_class, valid_import_payload
    ):
        """007 (FR-008): a regra de número de execuções ímpar/mínimo 5 vive
        no BenchmarkSerializer (US1/US2), não no model — ConfigurationImporter
        cria o BenchmarkConfig direto via .objects.create(), sem passar pelo
        serializer, então um arquivo importado com valor par ou abaixo do
        mínimo (ex.: de antes desta regra existir) continua sendo aceito
        normalmente, como restauração de dado existente."""
        real_model = SlmModel.objects.create(
            name="llama3", tag="latest", exact_version="sha256:12345", family="ollama", size="7B"
        )
        mock_factory = mock_factory_class.return_value
        mock_factory.create_ollama_model.return_value = real_model

        importer = ConfigurationImporter()

        payload_par = {**valid_import_payload, "benchmark_name": "Imported Par", "number_of_executions": 4}
        benchmark_par = importer.import_from_json(json.dumps(payload_par))
        assert benchmark_par.number_of_executions == 4

        payload_baixo = {**valid_import_payload, "benchmark_name": "Imported Baixo", "number_of_executions": 1}
        benchmark_baixo = importer.import_from_json(json.dumps(payload_baixo))
        assert benchmark_baixo.number_of_executions == 1

    @patch("benchmarks.services.configuration_importer.ModelFactory")
    def test_prompts_importados_persistem_na_biblioteca(self, mock_factory_class, valid_import_payload):
        """T014 (006c/US2): prompt de um manifesto importado passa a
        existir também na biblioteca (mesma regra do prompt criado inline
        via API, FR-008), além da cópia pertencente ao benchmark importado."""
        real_model = SlmModel.objects.create(
            name="llama3", tag="latest", exact_version="sha256:12345", family="ollama", size="7B"
        )
        mock_factory = mock_factory_class.return_value
        mock_factory.create_ollama_model.return_value = real_model

        importer = ConfigurationImporter()
        benchmark = importer.import_from_json(json.dumps(valid_import_payload))

        assert TextPrompt.objects.library().filter(label="q1").exists()
        copia = benchmark.prompts.get(label="q1")
        assert copia.source_prompt_id is not None
        assert copia.source_prompt.is_library_prompt is True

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