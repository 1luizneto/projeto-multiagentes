import pytest

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    ResponseEvaluation,
    SlmModel,
    TextPrompt,
)
from benchmarks.services import BenchmarkComparisonService, BenchmarkExecutor
from hardware_profiles.models import HardwareProfile
from ollama_metrics.models import OllamaMetric, ResourceUsageSample


class TestFavorable:
    """T004 (US1): helper puro _favorable — sem necessidade de banco."""

    def test_menor_valor_vence_quando_higher_is_better_false(self):
        assert BenchmarkComparisonService._favorable(1.0, 2.0, higher_is_better=False) == "a"
        assert BenchmarkComparisonService._favorable(2.0, 1.0, higher_is_better=False) == "b"

    def test_maior_valor_vence_quando_higher_is_better_true(self):
        assert BenchmarkComparisonService._favorable(2.0, 1.0, higher_is_better=True) == "a"
        assert BenchmarkComparisonService._favorable(1.0, 2.0, higher_is_better=True) == "b"

    def test_empate_retorna_tie(self):
        assert BenchmarkComparisonService._favorable(1.0, 1.0, higher_is_better=True) == "tie"
        assert BenchmarkComparisonService._favorable(0.0, 0.0, higher_is_better=False) == "tie"

    def test_valor_ausente_retorna_none(self):
        """Achado A1/U1 do /speckit-analyze: nunca elege vencedor com base
        em dado ausente."""
        assert BenchmarkComparisonService._favorable(None, 2.0, higher_is_better=True) is None
        assert BenchmarkComparisonService._favorable(1.0, None, higher_is_better=True) is None
        assert BenchmarkComparisonService._favorable(None, None, higher_is_better=True) is None


@pytest.fixture
def two_benchmarks_same_config(db):
    """Dois benchmarks com configuração idêntica (mesmo modelo/perfil,
    mesmos parâmetros de geração) — usado pra provar identical=True."""
    params_a = GenerationParameters.objects.create(
        temperature=0.7, seed=42, num_predict=256, num_ctx=2048
    )
    params_b = GenerationParameters.objects.create(
        temperature=0.7, seed=42, num_predict=256, num_ctx=2048
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:aaa", model_type=ModelType.TEXT, family="ollama", size="1B"
    )
    profile = HardwareProfile.objects.create(name="perfil-unico", vcpus=2, ram_mb=2048)

    benchmark_a = BenchmarkConfig.objects.create(
        name="Config Igual A", number_of_executions=20, timeout_seconds=120, generation_parameters=params_a
    )
    benchmark_a.slm_models.add(model)
    benchmark_a.hardware_profiles.add(profile)

    benchmark_b = BenchmarkConfig.objects.create(
        name="Config Igual B", number_of_executions=20, timeout_seconds=120, generation_parameters=params_b
    )
    benchmark_b.slm_models.add(model)
    benchmark_b.hardware_profiles.add(profile)

    return {"a": benchmark_a, "b": benchmark_b, "model": model, "profile": profile}


@pytest.mark.django_db
class TestDiffScalarFields:
    """T010 (US2): FR-007/FR-008 — diferenças de configuração."""

    def test_configuracao_identica_nao_gera_diferencas(self, two_benchmarks_same_config):
        differences = BenchmarkComparisonService._diff_scalar_fields(
            two_benchmarks_same_config["a"], two_benchmarks_same_config["b"]
        )
        assert differences == []

    def test_number_of_executions_diferente_aparece_em_differences(self, two_benchmarks_same_config):
        benchmark_b = two_benchmarks_same_config["b"]
        benchmark_b.number_of_executions = 30
        benchmark_b.save()

        differences = BenchmarkComparisonService._diff_scalar_fields(
            two_benchmarks_same_config["a"], benchmark_b
        )

        assert {"aspect": "number_of_executions", "a": 20, "b": 30} in differences

    def test_temperature_diferente_aparece_em_differences(self, two_benchmarks_same_config):
        benchmark_b = two_benchmarks_same_config["b"]
        benchmark_b.generation_parameters.temperature = 0.9
        benchmark_b.generation_parameters.save()

        differences = BenchmarkComparisonService._diff_scalar_fields(
            two_benchmarks_same_config["a"], benchmark_b
        )

        assert {
            "aspect": "generation_parameters.temperature", "a": 0.7, "b": 0.9,
        } in differences


@pytest.mark.django_db
class TestDiffSets:
    """T010 (US2): FR-009 — modelos/perfis exclusivos vs. comuns."""

    def test_conjuntos_identicos_ficam_todos_em_common(self, two_benchmarks_same_config):
        diff = BenchmarkComparisonService._diff_sets(
            two_benchmarks_same_config["a"], two_benchmarks_same_config["b"]
        )
        model_exact_version = two_benchmarks_same_config["model"].get_exact_version()

        assert diff["models"]["common"] == [model_exact_version]
        assert diff["models"]["only_a"] == []
        assert diff["models"]["only_b"] == []
        assert diff["hardware_profiles"]["common"] == ["perfil-unico"]

    def test_modelo_exclusivo_de_um_lado(self, two_benchmarks_same_config):
        benchmark_b = two_benchmarks_same_config["b"]
        extra_model = SlmModel.objects.create(
            name="phi3", tag="latest", exact_version="sha256:ccc", model_type=ModelType.TEXT, family="ollama", size="3B"
        )
        benchmark_b.slm_models.add(extra_model)

        diff = BenchmarkComparisonService._diff_sets(two_benchmarks_same_config["a"], benchmark_b)

        assert diff["models"]["only_b"] == [extra_model.get_exact_version()]
        assert diff["models"]["only_a"] == []


@pytest.mark.django_db
class TestCompareValidation:
    """T015 (US3): FR-002/FR-004 — compare() recusa entradas inválidas."""

    def test_recusa_comparar_benchmark_consigo_mesmo(self, two_benchmarks_same_config):
        benchmark_a = two_benchmarks_same_config["a"]

        with pytest.raises(ValueError, match="consigo mesmo"):
            BenchmarkComparisonService().compare(benchmark_a, benchmark_a)

    def test_recusa_benchmark_sem_execucao_concluida(self, two_benchmarks_same_config):
        benchmark_a = two_benchmarks_same_config["a"]
        prompt = TextPrompt.objects.create(benchmark_config=benchmark_a, label="q", text="Oi")
        Execution.objects.create(
            benchmark=benchmark_a, model=two_benchmarks_same_config["model"],
            hardware_profile=two_benchmarks_same_config["profile"], prompt=prompt,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=10,
        )
        params_pending = GenerationParameters.objects.create(temperature=0.5)
        benchmark_pending = BenchmarkConfig.objects.create(
            name="Ainda Não Rodou", number_of_executions=5, generation_parameters=params_pending
        )

        with pytest.raises(ValueError, match="Ainda Não Rodou"):
            BenchmarkComparisonService().compare(benchmark_pending, benchmark_a)


@pytest.fixture
def benchmark_com_recursos_e_qualidade(db):
    """Um benchmark com 1 execução COMPLETED que tem amostra de recurso
    (ResourceUsageSample), ground-truth no prompt e OllamaMetric com
    tamanho em disco — usado como o lado "disponível" nos testes de US4."""
    params = GenerationParameters.objects.create(temperature=0.7)
    benchmark = BenchmarkConfig.objects.create(
        name="Com Recursos", number_of_executions=1, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="model-x", tag="latest", exact_version="sha256:xxx", model_type=ModelType.TEXT, family="ollama", size="7B"
    )
    profile = HardwareProfile.objects.create(name="perfil-x", vcpus=2, ram_mb=2048)
    prompt = TextPrompt.objects.create(
        benchmark_config=benchmark, label="q", text="Pergunta", expected_response="Resposta certa"
    )
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)
    execution = Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
        attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
        response_time=1.0, generated_tokens=10, generated_response="Resposta certa",
    )
    ResourceUsageSample.objects.create(
        execution_id=str(execution.id), peak_ram_mb=1500.0, avg_cpu_percent=50.0,
        sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
    )
    OllamaMetric.objects.create(
        execution_id=str(execution.id), model_name="model-x", repetition_number=1,
        model_disk_size_bytes=1_300_000_000,
    )
    return {"benchmark": benchmark, "model": model, "execution": execution}


@pytest.fixture
def benchmark_sem_recursos_e_qualidade(db):
    """Um benchmark com 1 execução COMPLETED SEM amostra de recurso e SEM
    ground-truth — usado como o lado "indisponível" nos testes de US4."""
    params = GenerationParameters.objects.create(temperature=0.7)
    benchmark = BenchmarkConfig.objects.create(
        name="Sem Recursos", number_of_executions=1, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="model-y", tag="latest", exact_version="sha256:yyy", model_type=ModelType.TEXT, family="ollama", size="3B"
    )
    profile = HardwareProfile.objects.create(name="perfil-y", vcpus=2, ram_mb=2048)
    prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q", text="Pergunta sem gabarito")
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)
    Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
        attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
        response_time=1.0, generated_tokens=10, generated_response="Qualquer resposta",
    )
    return {"benchmark": benchmark, "model": model}


def _make_benchmark(name):
    """020b: monta um benchmark vazio (sem execuções) com 1 modelo/1
    perfil/1 prompt -- os testes de latency_statistical_test adicionam as
    execuções que precisam por cima, com os response_time/is_cold_start
    que cada cenário exige."""
    params = GenerationParameters.objects.create(temperature=0.7)
    benchmark = BenchmarkConfig.objects.create(
        name=name, number_of_executions=5, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name=f"model-{name}", tag="latest", exact_version=f"sha256:{name}",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )
    profile = HardwareProfile.objects.create(name=f"perfil-{name}", vcpus=2, ram_mb=2048)
    prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q", text="Pergunta")
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)
    return benchmark, model, profile, prompt


def _add_executions(
    benchmark, model, profile, prompt, times, is_cold_start=False, start_attempt=1,
    run_number=1,
):
    for i, t in enumerate(times, start=start_attempt):
        Execution.objects.create(
            benchmark=benchmark, model=model, hardware_profile=profile, prompt=prompt,
            attempt_number=i, status=ExecutionStatus.COMPLETED, is_cold_start=is_cold_start,
            response_time=t, generated_tokens=10, run_number=run_number,
        )


@pytest.mark.django_db
class TestComparePerformanceLatencyStatisticalTest:
    """020b (US1): latency_statistical_test em _compare_performance."""

    def test_indisponivel_quando_um_lado_sem_amostra_warm(self):
        """T006a: benchmark_b só tem execução de cold start (nenhuma
        warm) -- has_sufficient_warm_samples é False, teste não roda."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Perf A Sem Warm")
        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [1.0, 1.1, 1.2, 1.3, 1.4])

        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Perf B Sem Warm")
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [9.0], is_cold_start=True)

        result = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)

        test_result = result["metrics"]["performance"]["latency_statistical_test"]
        assert test_result["available"] is False
        # T019 (Convergence, achado F1): shape completo em None quando
        # indisponível -- não só statistic/p_value.
        assert test_result["statistic"] is None
        assert test_result["p_value"] is None
        assert test_result["effect_size"] is None
        assert test_result["significant"] is None
        assert test_result["practical_difference"] is None

    def test_indisponivel_quando_um_lado_tem_so_uma_amostra_warm(self):
        """T006b (achado I1 do /speckit-analyze): has_sufficient_warm_samples
        sozinho (len > 0) NÃO é suficiente -- precisa de len >= 2 de cada
        lado pro teste estatístico rodar."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Perf A Uma Warm")
        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [1.0, 1.1, 1.2, 1.3, 1.4])

        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Perf B Uma Warm")
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [5.0])  # só 1 warm

        result = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)

        performance = result["metrics"]["performance"]
        # has_sufficient_warm_samples é True (len > 0), mas isso sozinho
        # não basta -- é exatamente o achado I1.
        assert performance["has_sufficient_warm_samples"]["b"] is True
        assert performance["latency_statistical_test"]["available"] is False

    def test_disponivel_com_amostra_suficiente_e_favorable_inalterado(self):
        """T007: com amostra warm suficiente (>=2) dos dois lados, o teste
        roda e favorable de latency_seconds_mean/p95 continua exatamente
        como já era antes desta feature (decisão de /speckit-clarify,
        FR-007) -- o teste estatístico não influencia favorable."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Perf A Suficiente")
        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [1.0, 1.1, 1.2, 1.3, 1.4])

        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Perf B Suficiente")
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [5.0, 5.1, 5.2, 5.3, 5.4])

        result = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)

        performance = result["metrics"]["performance"]
        test_result = performance["latency_statistical_test"]
        assert test_result["available"] is True
        # T019 (Convergence, achado F1, spec.md SC-001): shape completo
        # presente quando disponível -- não só statistic/p_value.
        assert test_result["statistic"] is not None
        assert test_result["p_value"] is not None
        assert test_result["effect_size"] is not None
        assert test_result["significant"] is not None
        assert test_result["practical_difference"] is not None
        # favorable continua decidido só pelo valor bruto (mean/p95), como
        # sempre foi -- não é gateado pela significância (Clarifications).
        assert performance["latency_seconds_mean"]["favorable"] == "a"
        assert performance["latency_seconds_p95"]["favorable"] == "a"

    def test_practical_difference_presente_quando_significativo(self):
        """T013 (US3, FR-004): diferença significativa -> practical_difference
        é uma string com a razão entre as medianas (research.md item 4,
        reaproveita calculate_statistics -- não recalcula mediana)."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Perf A Pratico")
        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [1.0, 1.1, 1.2, 1.3, 1.4])

        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Perf B Pratico")
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [5.0, 5.1, 5.2, 5.3, 5.4])

        result = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)

        test_result = result["metrics"]["performance"]["latency_statistical_test"]
        assert test_result["significant"] is True
        assert isinstance(test_result["practical_difference"], str)
        assert "×" in test_result["practical_difference"]

    def test_practical_difference_indica_sem_diferenca_quando_nao_significativo(self):
        """T014 (US3, FR-005, achado U1 do /speckit-analyze): diferença NÃO
        significativa -> practical_difference é uma mensagem explícita
        dizendo que não há diferença detectável -- nunca `null`/omitido,
        pra não deixar essa informação implícita só em `significant`."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Perf A Sem Diferenca")
        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [1.0, 2.0, 3.0, 4.0, 5.0])

        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Perf B Sem Diferenca")
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [1.0, 2.0, 3.0, 4.0, 5.0])

        result = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)

        test_result = result["metrics"]["performance"]["latency_statistical_test"]
        assert test_result["significant"] is False
        assert test_result["practical_difference"] is not None
        assert "diferença" in test_result["practical_difference"].lower()


@pytest.mark.django_db
class TestCompareResourcesQualityDisk:
    """T021 (US4): FR-005a/FR-005b/FR-005c — achado A1 do /speckit-analyze:
    disponibilidade por lado (available_a/available_b), não um único
    `available`."""

    def test_compare_resources_disponibilidade_mista(
        self, benchmark_com_recursos_e_qualidade, benchmark_sem_recursos_e_qualidade
    ):
        service = BenchmarkComparisonService()
        result = service._compare_resources(
            benchmark_com_recursos_e_qualidade["benchmark"],
            benchmark_sem_recursos_e_qualidade["benchmark"],
        )

        assert result["available_a"] is True
        assert result["available_b"] is False
        assert result["peak_ram_mb"]["a"] == 1500.0
        assert result["peak_ram_mb"]["b"] is None
        # Sem dado dos dois lados -> não elege vencedor (achado A1).
        assert result["peak_ram_mb"]["favorable"] is None

    def test_compare_resources_ambos_disponiveis_elege_favoravel(
        self, benchmark_com_recursos_e_qualidade
    ):
        # Segundo benchmark com RAM maior -> o primeiro (menor RAM) vence.
        params = GenerationParameters.objects.create(temperature=0.7)
        benchmark_b = BenchmarkConfig.objects.create(
            name="Com Recursos B", number_of_executions=1, generation_parameters=params
        )
        model_b = SlmModel.objects.create(
            name="model-z", tag="latest", exact_version="sha256:zzz", model_type=ModelType.TEXT, family="ollama", size="7B"
        )
        profile_b = HardwareProfile.objects.create(name="perfil-z", vcpus=2, ram_mb=2048)
        prompt_b = TextPrompt.objects.create(benchmark_config=benchmark_b, label="q", text="Pergunta B")
        benchmark_b.slm_models.add(model_b)
        benchmark_b.hardware_profiles.add(profile_b)
        execution_b = Execution.objects.create(
            benchmark=benchmark_b, model=model_b, hardware_profile=profile_b, prompt=prompt_b,
            attempt_number=1, status=ExecutionStatus.COMPLETED, is_cold_start=False,
            response_time=1.0, generated_tokens=10,
        )
        ResourceUsageSample.objects.create(
            execution_id=str(execution_b.id), peak_ram_mb=3000.0, avg_cpu_percent=80.0,
            sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
        )

        service = BenchmarkComparisonService()
        result = service._compare_resources(
            benchmark_com_recursos_e_qualidade["benchmark"], benchmark_b
        )

        assert result["available_a"] is True
        assert result["available_b"] is True
        assert result["peak_ram_mb"]["favorable"] == "a"  # 1500 < 3000

    def test_compare_quality_disponibilidade_mista(
        self, benchmark_com_recursos_e_qualidade, benchmark_sem_recursos_e_qualidade
    ):
        """T019 (US-22/US3): bloco `metrics.quality` passa a vir de
        `ResponseEvaluation` (avaliação real do juiz de IA), não mais do
        proxy ingênuo de sobreposição de texto — data-model.md."""
        ResponseEvaluation.objects.create(
            execution=benchmark_com_recursos_e_qualidade["execution"],
            score=0.9, rationale="Corresponde ao gabarito.", judge_model="gemini-2.5-flash",
        )

        service = BenchmarkComparisonService()
        result = service._compare_quality(
            benchmark_com_recursos_e_qualidade["benchmark"],
            benchmark_sem_recursos_e_qualidade["benchmark"],
        )

        assert result["available_a"] is True
        assert result["available_b"] is False
        assert result["avg_score"]["a"] == 0.9
        assert result["avg_score"]["b"] is None
        assert result["avg_score"]["favorable"] is None
        assert "exact_match_rate" not in result
        assert "avg_jaccard_similarity" not in result

    def test_compare_quality_ambos_disponiveis_elege_favoravel(
        self, benchmark_com_recursos_e_qualidade
    ):
        """T019 (US-22/US3): maior `avg_score` vence quando os dois lados
        têm avaliação corrente."""
        ResponseEvaluation.objects.create(
            execution=benchmark_com_recursos_e_qualidade["execution"],
            score=0.5, rationale="Parcial.", judge_model="gemini-2.5-flash",
        )

        params_b = GenerationParameters.objects.create(temperature=0.7)
        benchmark_b = BenchmarkConfig.objects.create(
            name="Com Qualidade B", number_of_executions=1, generation_parameters=params_b
        )
        model_b = SlmModel.objects.create(
            name="model-qual-b", tag="latest", exact_version="sha256:qualb",
            model_type=ModelType.TEXT, family="ollama", size="7B",
        )
        profile_b = HardwareProfile.objects.create(name="perfil-qual-b", vcpus=2, ram_mb=2048)
        prompt_b = TextPrompt.objects.create(
            benchmark_config=benchmark_b, label="q", text="Pergunta B", expected_response="Gabarito B"
        )
        benchmark_b.slm_models.add(model_b)
        benchmark_b.hardware_profiles.add(profile_b)
        execution_b = Execution.objects.create(
            benchmark=benchmark_b, model=model_b, hardware_profile=profile_b, prompt=prompt_b,
            attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response="Resposta B",
        )
        ResponseEvaluation.objects.create(
            execution=execution_b, score=0.95, rationale="Ótima.", judge_model="gemini-2.5-flash",
        )

        service = BenchmarkComparisonService()
        result = service._compare_quality(
            benchmark_com_recursos_e_qualidade["benchmark"], benchmark_b
        )

        assert result["available_a"] is True
        assert result["available_b"] is True
        assert result["avg_score"]["favorable"] == "b"  # 0.95 > 0.5

    def test_compare_disk_sem_favorable(
        self, benchmark_com_recursos_e_qualidade, benchmark_sem_recursos_e_qualidade
    ):
        service = BenchmarkComparisonService()
        result = service._compare_disk(
            benchmark_com_recursos_e_qualidade["benchmark"],
            benchmark_sem_recursos_e_qualidade["benchmark"],
        )

        models_by_name = {m["model_name"]: m for m in result["models"]}
        assert models_by_name["model-x"]["a"] == 1_300_000_000
        assert models_by_name["model-x"]["b"] is None
        assert "favorable" not in models_by_name["model-x"]


@pytest.mark.django_db
class TestCompareIgnoraRodadaAnterior:
    """T014-T015 (US1, 011c): _validate/_compare_performance/_execution_ids/
    _model_disk_sizes consideram só a rodada atual; reexecutar A não afeta B."""

    def test_compare_performance_ignora_rodada_anterior(self):
        """T014: sample_size/latência refletem só a rodada atual de A."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("A011c")
        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("B011c")

        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [100.0, 100.0], run_number=1)
        benchmark_a.current_run_number = 2
        benchmark_a.save()
        _add_executions(
            benchmark_a, model_a, profile_a, prompt_a, [1.0, 1.0],
            run_number=2, start_attempt=3,
        )
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [1.0, 1.0], run_number=1)

        result = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)
        perf = result["metrics"]["performance"]

        assert perf["sample_size"]["a"] == 2
        assert perf["latency_seconds_mean"]["a"] == 1.0

    def test_validate_considera_so_rodada_atual(self):
        """T014: _validate() (has_completed) recusa quando a rodada ATUAL
        ainda não tem nenhuma COMPLETED, mesmo com rodada anterior completa."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Aval011c")
        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Bval011c")

        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [1.0], run_number=1)
        benchmark_a.current_run_number = 2
        benchmark_a.save()
        Execution.objects.create(
            benchmark=benchmark_a, model=model_a, hardware_profile=profile_a, prompt=prompt_a,
            attempt_number=1, status=ExecutionStatus.PENDING, run_number=2,
        )
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [1.0], run_number=1)

        with pytest.raises(ValueError, match="Aval011c"):
            BenchmarkComparisonService().compare(benchmark_a, benchmark_b)

    def test_model_disk_sizes_ignora_rodada_anterior(self):
        """T015(a): achado F1 do /speckit-analyze — _model_disk_sizes() é um
        ponto de leitura distinto de _execution_ids(), também precisa do filtro."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Adisk011c")
        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Bdisk011c")

        exec_antiga = Execution.objects.create(
            benchmark=benchmark_a, model=model_a, hardware_profile=profile_a, prompt=prompt_a,
            attempt_number=1, status=ExecutionStatus.COMPLETED, response_time=1.0,
            generated_tokens=10, run_number=1,
        )
        OllamaMetric.objects.create(
            execution_id=str(exec_antiga.id), model_name=model_a.name, repetition_number=1,
            model_disk_size_bytes=999_000_000,
        )
        benchmark_a.current_run_number = 2
        benchmark_a.save()
        exec_atual = Execution.objects.create(
            benchmark=benchmark_a, model=model_a, hardware_profile=profile_a, prompt=prompt_a,
            attempt_number=1, status=ExecutionStatus.COMPLETED, response_time=1.0,
            generated_tokens=10, run_number=2,
        )
        OllamaMetric.objects.create(
            execution_id=str(exec_atual.id), model_name=model_a.name, repetition_number=1,
            model_disk_size_bytes=1_300_000_000,
        )
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [1.0], run_number=1)

        result = BenchmarkComparisonService().compare(benchmark_a, benchmark_b)

        models_by_name = {m["model_name"]: m for m in result["metrics"]["disk"]["models"]}
        assert models_by_name[model_a.name]["a"] == 1_300_000_000

    def test_reexecutar_benchmark_a_nao_afeta_benchmark_b(self):
        """T015(b): FR-005/SC-005 — achado F2 do /speckit-analyze."""
        benchmark_a, model_a, profile_a, prompt_a = _make_benchmark("Aiso011c")
        benchmark_b, model_b, profile_b, prompt_b = _make_benchmark("Biso011c")
        _add_executions(benchmark_a, model_a, profile_a, prompt_a, [1.0], run_number=1)
        _add_executions(benchmark_b, model_b, profile_b, prompt_b, [1.0], run_number=1)
        execucao_b_id = benchmark_b.executions.first().id

        BenchmarkExecutor().prepare_executions(benchmark_a)  # reexecuta só A

        benchmark_b.refresh_from_db()
        assert benchmark_b.current_run_number == 1
        assert benchmark_b.executions.count() == 1
        assert benchmark_b.executions.first().id == execucao_b_id
