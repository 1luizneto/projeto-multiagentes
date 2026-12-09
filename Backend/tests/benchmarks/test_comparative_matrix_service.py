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
from benchmarks.services import ComparativeMatrixService
from hardware_profiles.models import HardwareProfile
from ollama_metrics.models import ResourceUsageSample


def _criar_modelo(name):
    return SlmModel.objects.create(
        name=name, tag="latest", exact_version=f"sha256:{name}",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )


def _criar_perfil(name):
    return HardwareProfile.objects.create(name=name, vcpus=2, ram_mb=2048)


def _criar_benchmark(nome="Bench Matriz", n=5):
    params = GenerationParameters.objects.create(temperature=0.5)
    return BenchmarkConfig.objects.create(
        name=nome, number_of_executions=n, generation_parameters=params
    )


def _criar_execucao(
    benchmark, model, perfil, prompt, attempt=1, status=ExecutionStatus.COMPLETED,
    response_time=1.0, is_cold_start=False, generated_response="R", run_number=1,
):
    return Execution.objects.create(
        benchmark=benchmark, model=model, hardware_profile=perfil, prompt=prompt,
        attempt_number=attempt, status=status, response_time=response_time,
        generated_tokens=10 if status == ExecutionStatus.COMPLETED else None,
        is_cold_start=is_cold_start, generated_response=generated_response,
        run_number=run_number,
    )


def _avaliar(execution, score=0.8):
    return ResponseEvaluation.objects.create(
        execution=execution, score=score, rationale="OK", judge_model="gemini-2.5-flash",
    )


def _amostrar_recurso(execution, peak_ram_mb=1500.0):
    return ResourceUsageSample.objects.create(
        execution_id=str(execution.id), peak_ram_mb=peak_ram_mb, avg_cpu_percent=50.0,
        sampling_method=ResourceUsageSample.SamplingMethod.DOCKER_STATS,
    )


def _cell(result, model, perfil):
    return next(
        c for c in result["cells"]
        if c["model_id"] == str(model.id) and c["hardware_profile_id"] == str(perfil.id)
    )


@pytest.mark.django_db
class TestBuildMatrixBasic:
    """T004-T007 (US1): ComparativeMatrixService.build_matrix — matriz por
    combinação modelo x perfil, sem marcação de Pareto ainda (US2)."""

    def test_matriz_com_2x2_combinacoes_traz_metricas_corretas(self):
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil_x, perfil_y = _criar_perfil("perfil-x"), _criar_perfil("perfil-y")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil_x, perfil_y)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        combos = [(model_a, perfil_x), (model_a, perfil_y), (model_b, perfil_x), (model_b, perfil_y)]
        executions_by_combo = {}
        for model, perfil in combos:
            execs = [
                _criar_execucao(benchmark, model, perfil, prompt, attempt=i + 1, response_time=1.0 + i)
                for i in range(2)
            ]
            executions_by_combo[(model.id, perfil.id)] = execs

        alvo = executions_by_combo[(model_a.id, perfil_x.id)]
        for e in alvo:
            _avaliar(e, score=0.8)
            _amostrar_recurso(e, peak_ram_mb=1500.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert result["benchmark_id"] == str(benchmark.id)
        assert len(result["cells"]) == 4

        cell = _cell(result, model_a, perfil_x)
        assert cell["status"] == "dados_disponiveis"
        assert cell["latency_seconds_median"] == 1.5  # mediana de 1.0 e 2.0
        assert cell["quality_score_mean"] == 0.8
        assert cell["resource_peak_ram_mb"] == 1500.0
        # pareto_optimal é testado em TestBuildMatrixPareto (US2) — não é
        # preocupação deste teste, focado só na extração das métricas.

    def test_qualidade_nunca_avaliada_retorna_null(self):
        """FR-003: célula nunca avaliada por qualidade fica null, não erro/zero."""
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )
        _criar_execucao(benchmark, model, perfil, prompt)

        result = ComparativeMatrixService().build_matrix(benchmark)

        cell = _cell(result, model, perfil)
        assert cell["status"] == "dados_disponiveis"
        assert cell["quality_score_mean"] is None

    def test_celula_so_com_cold_start_retorna_latencia_null(self):
        """research.md item 4: sem amostra warm suficiente, latência fica null."""
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="Pergunta")
        _criar_execucao(benchmark, model, perfil, prompt, is_cold_start=True)

        result = ComparativeMatrixService().build_matrix(benchmark)

        cell = _cell(result, model, perfil)
        assert cell["status"] == "dados_disponiveis"
        assert cell["latency_seconds_median"] is None

    def test_celula_sem_amostragem_de_recurso_retorna_null(self):
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="Pergunta")
        _criar_execucao(benchmark, model, perfil, prompt)
        # Nenhuma ResourceUsageSample criada pra essa execução.

        result = ComparativeMatrixService().build_matrix(benchmark)

        cell = _cell(result, model, perfil)
        assert cell["resource_peak_ram_mb"] is None


@pytest.mark.django_db
class TestBuildMatrixPareto:
    """T012-T018 (US2): marcação de pareto_optimal e decisão de pareto_axes."""

    def test_dominancia_total_marca_so_a_dominante(self):
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        exec_a = _criar_execucao(benchmark, model_a, perfil, prompt, response_time=1.0)
        _avaliar(exec_a, score=0.9)
        _amostrar_recurso(exec_a, peak_ram_mb=1000.0)

        exec_b = _criar_execucao(benchmark, model_b, perfil, prompt, response_time=3.0)
        _avaliar(exec_b, score=0.5)
        _amostrar_recurso(exec_b, peak_ram_mb=2000.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert _cell(result, model_a, perfil)["pareto_optimal"] is True
        assert _cell(result, model_b, perfil)["pareto_optimal"] is False

    def test_trade_off_marca_ambas_pareto_otimas(self):
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        # A: latência menor, qualidade menor. B: latência maior, qualidade
        # maior. Mesmo recurso nos dois — nenhuma domina a outra.
        exec_a = _criar_execucao(benchmark, model_a, perfil, prompt, response_time=1.0)
        _avaliar(exec_a, score=0.5)
        _amostrar_recurso(exec_a, peak_ram_mb=1000.0)

        exec_b = _criar_execucao(benchmark, model_b, perfil, prompt, response_time=3.0)
        _avaliar(exec_b, score=0.9)
        _amostrar_recurso(exec_b, peak_ram_mb=1000.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert _cell(result, model_a, perfil)["pareto_optimal"] is True
        assert _cell(result, model_b, perfil)["pareto_optimal"] is True

    def test_pareto_axes_2_eixos_quando_nenhuma_celula_tem_qualidade(self):
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="Pergunta")

        exec_a = _criar_execucao(benchmark, model_a, perfil, prompt, response_time=1.0)
        _amostrar_recurso(exec_a, peak_ram_mb=1000.0)
        exec_b = _criar_execucao(benchmark, model_b, perfil, prompt, response_time=3.0)
        _amostrar_recurso(exec_b, peak_ram_mb=2000.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert result["pareto_axes"] == ["latencia", "recurso"]
        assert _cell(result, model_a, perfil)["pareto_optimal"] is True
        assert _cell(result, model_b, perfil)["pareto_optimal"] is False

    def test_pareto_axes_3_eixos_com_avaliacao_parcial(self):
        """/speckit-clarify: célula sem qualidade fica fora do cálculo,
        mesmo com pareto_axes usando os 3 eixos por causa de outra célula."""
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        exec_a = _criar_execucao(benchmark, model_a, perfil, prompt, response_time=1.0)
        _avaliar(exec_a, score=0.9)
        _amostrar_recurso(exec_a, peak_ram_mb=1000.0)

        exec_b = _criar_execucao(benchmark, model_b, perfil, prompt, response_time=3.0)
        _amostrar_recurso(exec_b, peak_ram_mb=2000.0)
        # exec_b nunca avaliada por qualidade.

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert result["pareto_axes"] == ["latencia", "qualidade", "recurso"]
        assert _cell(result, model_a, perfil)["pareto_optimal"] is True
        assert _cell(result, model_b, perfil)["pareto_optimal"] is None

    def test_empate_exato_marca_ambas_pareto_otimas(self):
        """FR-008/spec.md Edge Cases — achado E1 do /speckit-analyze."""
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        for model in (model_a, model_b):
            e = _criar_execucao(benchmark, model, perfil, prompt, response_time=1.0)
            _avaliar(e, score=0.8)
            _amostrar_recurso(e, peak_ram_mb=1000.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert _cell(result, model_a, perfil)["pareto_optimal"] is True
        assert _cell(result, model_b, perfil)["pareto_optimal"] is True

    def test_matriz_de_uma_celula_e_trivialmente_pareto_otima(self):
        """spec.md Edge Cases — achado E2 do /speckit-analyze."""
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )
        e = _criar_execucao(benchmark, model, perfil, prompt, response_time=1.0)
        _avaliar(e, score=0.8)
        _amostrar_recurso(e, peak_ram_mb=1000.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert len(result["cells"]) == 1
        assert _cell(result, model, perfil)["pareto_optimal"] is True

    def test_celula_sem_latencia_fica_fora_do_pareto_quando_eixo_e_usado(self):
        """research.md item 4 (generalização) — achado E3 do /speckit-analyze."""
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        exec_a = _criar_execucao(benchmark, model_a, perfil, prompt, response_time=1.0)
        _avaliar(exec_a, score=0.9)
        _amostrar_recurso(exec_a, peak_ram_mb=1000.0)

        # model_b só tem execução cold-start (sem amostra warm) -> latência
        # indisponível, mas qualidade e recurso disponíveis.
        exec_b = _criar_execucao(benchmark, model_b, perfil, prompt, is_cold_start=True)
        _avaliar(exec_b, score=0.7)
        _amostrar_recurso(exec_b, peak_ram_mb=1200.0)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert result["pareto_axes"] == ["latencia", "qualidade", "recurso"]
        assert _cell(result, model_b, perfil)["pareto_optimal"] is None
        assert _cell(result, model_a, perfil)["pareto_optimal"] is True


@pytest.mark.django_db
class TestBuildMatrixSemDados:
    """T021 (US3): combinação sem nenhuma execução COMPLETED aparece como
    sem_dados, fora do Pareto, sem afetar as demais células."""

    def test_combinacao_100_por_cento_falhada_aparece_como_sem_dados(self):
        benchmark = _criar_benchmark()
        model_a, model_b = _criar_modelo("model-a"), _criar_modelo("model-b")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model_a, model_b)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )

        exec_a = _criar_execucao(benchmark, model_a, perfil, prompt, response_time=1.0)
        _avaliar(exec_a, score=0.9)
        _amostrar_recurso(exec_a, peak_ram_mb=1000.0)

        # model_b: todas as execuções falharam/tiveram timeout — zero COMPLETED.
        _criar_execucao(
            benchmark, model_b, perfil, prompt, status=ExecutionStatus.FAILED,
            response_time=None, generated_response=None,
        )
        _criar_execucao(
            benchmark, model_b, perfil, prompt, attempt=2, status=ExecutionStatus.TIMEOUT,
            response_time=None, generated_response=None,
        )

        result = ComparativeMatrixService().build_matrix(benchmark)

        cell_b = _cell(result, model_b, perfil)
        assert cell_b["status"] == "sem_dados"
        assert cell_b["latency_seconds_median"] is None
        assert cell_b["quality_score_mean"] is None
        assert cell_b["resource_peak_ram_mb"] is None
        assert cell_b["pareto_optimal"] is None

        # A não é afetada pela ausência de dados de B.
        cell_a = _cell(result, model_a, perfil)
        assert cell_a["status"] == "dados_disponiveis"
        assert cell_a["pareto_optimal"] is True


@pytest.mark.django_db
class TestBuildMatrixIgnoraRodadaAnterior:
    """T011 (US1, 011c): build_matrix() considera só a rodada atual —
    execuções de rodada anterior nunca entram na matriz."""

    def test_ignora_execucoes_de_rodada_anterior(self):
        benchmark = _criar_benchmark()
        model = _criar_modelo("model-a")
        perfil = _criar_perfil("perfil-x")
        benchmark.slm_models.add(model)
        benchmark.hardware_profiles.add(perfil)
        prompt = TextPrompt.objects.create(benchmark_config=benchmark, label="q1", text="Pergunta")

        _criar_execucao(benchmark, model, perfil, prompt, response_time=100.0, run_number=1)
        benchmark.current_run_number = 2
        benchmark.save()
        _criar_execucao(benchmark, model, perfil, prompt, response_time=1.0, run_number=2)

        result = ComparativeMatrixService().build_matrix(benchmark)

        assert len(result["cells"]) == 1
        assert result["cells"][0]["latency_seconds_median"] == 1.0


@pytest.mark.django_db
class TestQualidadeEmClassificacao:
    """Benchmark de classificação (gabaritos são rótulos): a qualidade da
    matriz é a acurácia determinística, sem precisar do LLM juiz."""

    def _montar(self, respostas_por_modelo):
        benchmark = _criar_benchmark("Bench Classif")
        perfil = _criar_perfil("2cpu-4gb")
        benchmark.hardware_profiles.add(perfil)
        gabaritos = ["positivo", "neutro", "negativo", "positivo"]
        prompts = [
            TextPrompt.objects.create(
                benchmark_config=benchmark, label=f"b2w-{i}", text="Avaliação",
                expected_response=g,
            )
            for i, g in enumerate(gabaritos)
        ]
        modelos = {}
        for nome, respostas in respostas_por_modelo.items():
            model = _criar_modelo(nome)
            benchmark.slm_models.add(model)
            for i, (prompt, resposta) in enumerate(zip(prompts, respostas)):
                ex = _criar_execucao(
                    benchmark, model, perfil, prompt, response_time=1.0 + i,
                    generated_response=resposta,
                )
                _amostrar_recurso(ex)
            modelos[nome] = model
        return benchmark, perfil, modelos

    def test_qualidade_e_a_acuracia_com_invalida_contando_como_erro(self):
        benchmark, perfil, modelos = self._montar({
            "bom": ["Positivo.", "neutro", "Negativo", "positivo"],
            "ruim": ["negativo", "negativo", "negativo", "não sei"],
        })

        result = ComparativeMatrixService().build_matrix(benchmark)

        bom, ruim = _cell(result, modelos["bom"], perfil), _cell(result, modelos["ruim"], perfil)
        assert bom["quality_score_mean"] == 1.0
        assert ruim["quality_score_mean"] == 0.25
        assert bom["quality_source"] == ruim["quality_source"] == "acuracia"
        assert result["pareto_axes"] == ["latencia", "qualidade", "recurso"]

    def test_acuracia_prevalece_sobre_nota_do_juiz(self):
        benchmark, perfil, modelos = self._montar({"m": ["positivo", "neutro", "negativo", "negativo"]})
        for ex in Execution.objects.filter(benchmark=benchmark):
            _avaliar(ex, score=0.1)

        cell = _cell(ComparativeMatrixService().build_matrix(benchmark), modelos["m"], perfil)

        assert cell["quality_score_mean"] == 0.75
        assert cell["quality_source"] == "acuracia"

    def test_benchmark_sem_rotulos_continua_usando_o_juiz(self):
        benchmark = _criar_benchmark()
        model, perfil = _criar_modelo("model-a"), _criar_perfil("perfil-x")
        prompt = TextPrompt.objects.create(
            benchmark_config=benchmark, label="q1", text="Pergunta", expected_response="Gabarito"
        )
        ex = _criar_execucao(benchmark, model, perfil, prompt)
        _avaliar(ex, score=0.8)

        cell = _cell(ComparativeMatrixService().build_matrix(benchmark), model, perfil)

        assert cell["quality_score_mean"] == 0.8
        assert cell["quality_source"] == "juiz"
