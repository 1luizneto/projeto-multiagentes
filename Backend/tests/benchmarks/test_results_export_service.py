import pytest

from benchmarks.models import (
    BenchmarkConfig,
    BenchmarkConfiguration,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    ResponseEvaluation,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import ConfigurationExporter, ResultsExportService
from hardware_profiles.models import HardwareProfile
from ollama_metrics.models import OllamaMetric, ResourceUsageSample


@pytest.fixture
def benchmark_basico(db):
    """Um benchmark com 1 perfil de hardware, 1 modelo, 1 prompt — sem
    nenhuma execução ainda. Base pros demais fixtures/testes."""
    params = GenerationParameters.objects.create(temperature=0.5, seed=7)
    benchmark = BenchmarkConfig.objects.create(
        name="Bench Export Básico", number_of_executions=2, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:aaa",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )
    profile = HardwareProfile.objects.create(name="perfil-export", vcpus=2, ram_mb=2048)
    prompt = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q1", text="Qual a capital da França?",
        expected_response="Paris",
    )
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)
    return {"benchmark": benchmark, "model": model, "profile": profile, "prompt": prompt}


@pytest.fixture
def benchmark_com_execucoes(benchmark_basico):
    """Duas execuções: uma COMPLETED com métricas completas (latência +
    recurso), outra TIMEOUT sem hardware_profile associado e sem nenhuma
    métrica — cobre os dois lados de FR-008/FR-003."""
    benchmark = benchmark_basico["benchmark"]
    model = benchmark_basico["model"]
    profile = benchmark_basico["profile"]
    prompt = benchmark_basico["prompt"]

    completed = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
        attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=True,
        generated_response="Paris.", response_time=1.42, generated_tokens=18,
        metrics={"exact_match": True, "jaccard_similarity": 1.0},
    )
    OllamaMetric.objects.create(
        execution_id=str(completed.id), model_name="llama3.2:1b", repetition_number=1,
        total_duration_ns=1_420_000_000, load_duration_ns=210_000_000,
        prompt_eval_count=12, eval_count=18, eval_duration_ns=980_000_000,
        tokens_per_second=18.4, ttft_ms=230.5,
    )
    ResourceUsageSample.objects.create(
        execution_id=str(completed.id), peak_ram_mb=1820.5, avg_cpu_percent=65.2,
        avg_cpu_freq_mhz=2400.0, min_cpu_freq_mhz=2200.0,
        avg_temperature_celsius=61.0, max_temperature_celsius=68.0,
        throttling_suspected=False, throttling_reason="",
        sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
    )

    timed_out = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=None, prompt=prompt,
        attempt_number=2, status=ExecutionStatus.TIMEOUT,
        error="Timeout: modelo não respondeu em 120s.",
    )

    return {**benchmark_basico, "completed": completed, "timed_out": timed_out}


@pytest.mark.django_db
class TestBuildConfigSection:
    """T004 (US1): FR-009 / research.md Decisão 2."""

    def test_usa_snapshot_quando_existe(self, benchmark_basico):
        benchmark = benchmark_basico["benchmark"]
        config_dict = ConfigurationExporter.build_config_dict(benchmark)
        snapshot = BenchmarkConfiguration.objects.create(
            identifier=f"snap_test_{benchmark.id.hex[:8]}", full_config=config_dict,
        )
        benchmark.snapshot = snapshot
        benchmark.save()

        config, source, checksum = ResultsExportService._build_config_section(benchmark)

        assert source == "snapshot"
        assert checksum == snapshot.checksum
        assert config == snapshot.full_config

    def test_reconstroi_ao_vivo_quando_nao_existe_snapshot(self, benchmark_basico):
        benchmark = benchmark_basico["benchmark"]
        assert benchmark.snapshot_id is None

        config, source, checksum = ResultsExportService._build_config_section(benchmark)

        assert source == "live"
        assert checksum is None
        assert config == ConfigurationExporter.build_config_dict(benchmark)

    def test_nao_cria_snapshot_novo_como_efeito_colateral(self, benchmark_basico):
        benchmark = benchmark_basico["benchmark"]
        antes = BenchmarkConfiguration.objects.count()

        ResultsExportService()._build_results_section(benchmark)
        ResultsExportService._build_config_section(benchmark)

        assert BenchmarkConfiguration.objects.count() == antes


@pytest.mark.django_db
class TestHardwareProfilesSection:
    """T005 (US1): research.md Decisão 3 — sempre ao vivo."""

    def test_lista_perfis_associados_ao_benchmark(self, benchmark_basico):
        benchmark = benchmark_basico["benchmark"]
        profile = benchmark_basico["profile"]

        section = ResultsExportService._hardware_profiles_section(benchmark)

        assert section == [
            {"id": str(profile.id), "name": profile.name, "vcpus": profile.vcpus, "ram_mb": profile.ram_mb}
        ]

    def test_lista_vazia_quando_benchmark_sem_perfil(self, db):
        params = GenerationParameters.objects.create(temperature=0.5)
        benchmark = BenchmarkConfig.objects.create(
            name="Sem Perfil", number_of_executions=1, generation_parameters=params
        )
        assert ResultsExportService._hardware_profiles_section(benchmark) == []

    def test_perfis_sempre_ao_vivo_mesmo_com_snapshot(self, benchmark_basico):
        """O snapshot (US-09) nunca incluiu hardware_profiles — a seção
        continua vindo de benchmark.hardware_profiles.all(), não do
        snapshot, independente de config_source."""
        benchmark = benchmark_basico["benchmark"]
        snapshot = BenchmarkConfiguration.objects.create(
            identifier=f"snap_hw_{benchmark.id.hex[:8]}",
            full_config=ConfigurationExporter.build_config_dict(benchmark),
        )
        benchmark.snapshot = snapshot
        benchmark.save()

        section = ResultsExportService._hardware_profiles_section(benchmark)

        assert len(section) == 1
        assert section[0]["name"] == benchmark_basico["profile"].name


@pytest.mark.django_db
class TestBuildResultsSection:
    """T006/T007 (US1): FR-003/FR-004/FR-005/FR-008."""

    def test_execucao_completa_traz_todas_as_metricas(self, benchmark_com_execucoes):
        benchmark = benchmark_com_execucoes["benchmark"]
        completed = benchmark_com_execucoes["completed"]
        profile = benchmark_com_execucoes["profile"]

        results = ResultsExportService()._build_results_section(benchmark)
        entry = next(r for r in results if r["execution_id"] == str(completed.id))

        assert entry["model_name"] == benchmark_com_execucoes["model"].get_exact_version()
        assert entry["prompt_label"] == "q1"
        assert entry["hardware_profile"] == {"id": str(profile.id), "name": profile.name}
        assert entry["attempt_number"] == 1
        assert entry["status"] == ExecutionStatus.COMPLETED
        assert entry["generated_response"] == "Paris."
        assert entry["response_time"] == 1.42
        assert entry["generated_tokens"] == 18
        assert entry["is_cold_start"] is True
        assert entry["error"] is None
        # T020 (US-22/US3): quality_evaluation vem de ResponseEvaluation
        # (avaliação real), não mais do proxy ingênuo — None quando a
        # execução ainda não tem nenhuma avaliação (nunca zerado/inventado).
        assert entry["quality_evaluation"] is None
        assert entry["latency_metrics"] == {
            "total_duration_ns": 1_420_000_000, "load_duration_ns": 210_000_000,
            "prompt_eval_count": 12, "eval_count": 18, "eval_duration_ns": 980_000_000,
            "tokens_per_second": 18.4, "ttft_ms": 230.5,
        }
        assert entry["resource_metrics"] == {
            "peak_ram_mb": 1820.5, "avg_cpu_percent": 65.2,
            "avg_cpu_freq_mhz": 2400.0, "min_cpu_freq_mhz": 2200.0,
            "avg_temperature_celsius": 61.0, "max_temperature_celsius": 68.0,
            "throttling_suspected": False, "throttling_reason": "",
        }

    def test_execucao_sem_metricas_traz_blocos_nulos_nunca_zerados(self, benchmark_com_execucoes):
        benchmark = benchmark_com_execucoes["benchmark"]
        timed_out = benchmark_com_execucoes["timed_out"]

        results = ResultsExportService()._build_results_section(benchmark)
        entry = next(r for r in results if r["execution_id"] == str(timed_out.id))

        assert entry["status"] == ExecutionStatus.TIMEOUT
        assert entry["error"] == "Timeout: modelo não respondeu em 120s."
        assert entry["hardware_profile"] is None
        assert entry["latency_metrics"] is None
        assert entry["resource_metrics"] is None
        assert entry["generated_response"] is None
        assert entry["response_time"] is None
        assert entry["quality_evaluation"] is None

    def test_execucao_com_avaliacao_traz_quality_evaluation_populado(self, benchmark_com_execucoes):
        """T020 (US-22/US3): entrada com ResponseEvaluation corrente traz
        score/rationale/judge_model/evaluated_at — mesma avaliação usada
        pela comparação (US-21, SC-005)."""
        completed = benchmark_com_execucoes["completed"]
        ResponseEvaluation.objects.create(
            execution=completed, score=0.85, rationale="Corresponde ao gabarito.",
            judge_model="gemini-2.5-flash",
        )

        results = ResultsExportService()._build_results_section(benchmark_com_execucoes["benchmark"])
        entry = next(r for r in results if r["execution_id"] == str(completed.id))

        assert entry["quality_evaluation"]["score"] == 0.85
        assert entry["quality_evaluation"]["rationale"] == "Corresponde ao gabarito."
        assert entry["quality_evaluation"]["judge_model"] == "gemini-2.5-flash"
        assert "evaluated_at" in entry["quality_evaluation"]

    def test_todas_as_execucoes_aparecem(self, benchmark_com_execucoes):
        benchmark = benchmark_com_execucoes["benchmark"]
        results = ResultsExportService()._build_results_section(benchmark)
        assert len(results) == benchmark.executions.count() == 2

    def test_benchmark_sem_execucoes_retorna_lista_vazia(self, benchmark_basico):
        benchmark = benchmark_basico["benchmark"]
        assert ResultsExportService()._build_results_section(benchmark) == []


@pytest.mark.django_db
class TestBuildExportDict:
    """T006/T007 (US1): montagem completa via build_export_dict()."""

    def test_documento_completo_para_benchmark_vazio(self, benchmark_basico):
        benchmark = benchmark_basico["benchmark"]
        doc = ResultsExportService().build_export_dict(benchmark)

        assert doc["benchmark"]["id"] == str(benchmark.id)
        assert doc["config_source"] == "live"
        assert doc["hardware_profiles"] != []
        assert doc["results"] == []
        assert "exported_at" in doc

    def test_documento_completo_para_benchmark_com_execucoes(self, benchmark_com_execucoes):
        benchmark = benchmark_com_execucoes["benchmark"]
        doc = ResultsExportService().build_export_dict(benchmark)

        assert len(doc["results"]) == 2
        assert doc["benchmark"]["status"] == benchmark.status


@pytest.mark.django_db
class TestBuildExportDictIgnoraRodadaAnterior:
    """T013 (US1, 011c): exportação considera só a rodada atual."""

    def test_execucao_de_rodada_anterior_nao_e_exportada(self, benchmark_basico):
        benchmark = benchmark_basico["benchmark"]
        model = benchmark_basico["model"]
        profile = benchmark_basico["profile"]
        prompt = benchmark_basico["prompt"]

        Execution.objects.create(
            benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Rodada 1",
            run_number=1,
        )
        benchmark.current_run_number = 2
        benchmark.save()
        execucao_atual = Execution.objects.create(
            benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Rodada 2",
            run_number=2,
        )

        doc = ResultsExportService().build_export_dict(benchmark)

        assert len(doc["results"]) == 1
        assert doc["results"][0]["execution_id"] == str(execucao_atual.id)
        assert doc["results"][0]["generated_response"] == "Rodada 2"
