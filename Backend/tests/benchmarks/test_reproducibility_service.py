"""RNF-02 (US3, T021): verificação de reprodutibilidade entre duas rodadas
(`run_number`) do mesmo benchmark — gate de configuração-base (FR-013) e,
só se ele passar, equivalência estatística de latência (FR-010) e
divergência de ambiente não-bloqueante (FR-011)."""

import pytest

from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    RunEnvironmentSnapshot,
    SlmModel,
    TextPrompt,
)
from benchmarks.services.reproducibility_service import (
    ConfigBaseMismatchError,
    ReproducibilityService,
    RunNotAvailableError,
)
from hardware_profiles.models import HardwareProfile

LATENCIAS_BASE = [1.00, 1.02, 0.98, 1.01, 0.99, 1.03, 0.97, 1.00]


@pytest.fixture
def cenario(db):
    params = GenerationParameters.objects.create(temperature=0.0, seed=42, num_ctx=2048)
    benchmark = BenchmarkConfig.objects.create(
        name="bench-repro", number_of_executions=8, generation_parameters=params
    )
    model = SlmModel.objects.create(
        name="llama3.2", tag="1b", exact_version="sha256:aaa",
        model_type=ModelType.TEXT, family="ollama", size="1B",
    )
    profile = HardwareProfile.objects.create(name="perfil-repro", vcpus=2, ram_mb=2048)
    benchmark.slm_models.add(model)
    benchmark.hardware_profiles.add(profile)
    prompt = TextPrompt.objects.create(label="q1", text="Capital do Brasil?", benchmark_config=benchmark)
    return {"benchmark": benchmark, "model": model, "profile": profile, "prompt": prompt}


def _rodada(cenario, run_number, latencias=LATENCIAS_BASE, *, model=None, profile=None,
            prompt=None, ollama_version="0.6.2", docker_version="27.3.1",
            params=None, snapshot=True, status=ExecutionStatus.COMPLETED):
    benchmark = cenario["benchmark"]
    for i, latencia in enumerate(latencias, start=1):
        Execution.objects.create(
            benchmark=benchmark,
            model=model or cenario["model"],
            hardware_profile=profile or cenario["profile"],
            prompt=prompt or cenario["prompt"],
            attempt_number=i,
            run_number=run_number,
            status=status,
            response_time=latencia,
            is_cold_start=(i == 1),
        )
    if snapshot:
        RunEnvironmentSnapshot.objects.create(
            benchmark=benchmark,
            run_number=run_number,
            docker_version=docker_version,
            ollama_version=ollama_version,
            generation_parameters_snapshot=params or benchmark.generation_parameters.to_dict(),
        )
    BenchmarkConfig.objects.filter(pk=benchmark.pk).update(current_run_number=run_number)
    benchmark.refresh_from_db()


@pytest.mark.django_db
class TestGateDeConfiguracaoBase:
    """FR-009/FR-013: diverge → recusa, sem calcular nada estatístico."""

    def test_parametros_de_geracao_diferentes_entre_rodadas_recusam(self, cenario):
        _rodada(cenario, 1)
        alterados = {**cenario["benchmark"].generation_parameters.to_dict(), "seed": 7}
        _rodada(cenario, 2, params=alterados)

        with pytest.raises(ConfigBaseMismatchError) as exc:
            ReproducibilityService().check(cenario["benchmark"], 1, 2)

        assert {"aspect": "generation_parameters.seed", "run_a": 42, "run_b": 7} in (
            exc.value.differences
        )

    def test_modelo_diferente_entre_rodadas_recusa(self, cenario):
        outro = SlmModel.objects.create(
            name="phi3", tag="mini", exact_version="sha256:bbb",
            model_type=ModelType.TEXT, family="ollama", size="3B",
        )
        _rodada(cenario, 1)
        _rodada(cenario, 2, model=outro)

        with pytest.raises(ConfigBaseMismatchError) as exc:
            ReproducibilityService().check(cenario["benchmark"], 1, 2)

        aspectos = {d["aspect"] for d in exc.value.differences}
        assert aspectos == {"models"}

    def test_prompt_diferente_entre_rodadas_recusa(self, cenario):
        outro_prompt = TextPrompt.objects.create(
            label="q2", text="Outra pergunta?", benchmark_config=cenario["benchmark"]
        )
        _rodada(cenario, 1)
        _rodada(cenario, 2, prompt=outro_prompt)

        with pytest.raises(ConfigBaseMismatchError) as exc:
            ReproducibilityService().check(cenario["benchmark"], 1, 2)

        assert {d["aspect"] for d in exc.value.differences} == {"prompts"}

    def test_id_diferente_de_generation_parameters_nao_conta_como_divergencia(self, cenario):
        """Só os valores importam — um GenerationParameters recriado com os
        mesmos valores não muda a configuração-base."""
        _rodada(cenario, 1)
        mesmo_valor = {**cenario["benchmark"].generation_parameters.to_dict(), "id": "outro-id"}
        _rodada(cenario, 2, params=mesmo_valor)

        resultado = ReproducibilityService().check(cenario["benchmark"], 1, 2)

        assert resultado["latency_equivalence"]["available"] is True


@pytest.mark.django_db
class TestComparacaoDeResultado:
    def test_rodadas_parecidas_sao_equivalentes(self, cenario):
        _rodada(cenario, 1)
        _rodada(cenario, 2, [t + 0.001 for t in LATENCIAS_BASE])

        resultado = ReproducibilityService().check(cenario["benchmark"], 1, 2)

        eq = resultado["latency_equivalence"]
        assert eq["available"] is True
        assert eq["significant"] is False
        assert eq["verdict"] == "equivalent"
        assert resultado["environment_diff"] == {"identical": True, "differences": []}

    def test_rodadas_bem_diferentes_sao_divergentes(self, cenario):
        _rodada(cenario, 1)
        _rodada(cenario, 2, [t * 3 for t in LATENCIAS_BASE])

        eq = ReproducibilityService().check(cenario["benchmark"], 1, 2)["latency_equivalence"]

        assert eq["significant"] is True
        assert eq["verdict"] == "divergent"

    def test_amostra_warm_insuficiente_fica_indisponivel(self, cenario):
        _rodada(cenario, 1, [1.0, 1.0])  # só 1 warm (a 1ª é cold start)
        _rodada(cenario, 2)

        eq = ReproducibilityService().check(cenario["benchmark"], 1, 2)["latency_equivalence"]

        assert eq == {
            "available": False, "statistic": None, "p_value": None,
            "effect_size": None, "significant": None, "verdict": None,
        }

    def test_divergencia_de_ambiente_sinaliza_mas_nao_bloqueia(self, cenario):
        """FR-011: ao contrário do gate, só informa."""
        _rodada(cenario, 1, ollama_version="0.6.1")
        _rodada(cenario, 2, ollama_version="0.6.2")

        resultado = ReproducibilityService().check(cenario["benchmark"], 1, 2)

        assert resultado["environment_diff"] == {
            "identical": False,
            "differences": [{"aspect": "ollama_version", "run_a": "0.6.1", "run_b": "0.6.2"}],
        }
        assert resultado["latency_equivalence"]["verdict"] == "equivalent"

    def test_padrao_compara_as_duas_rodadas_mais_recentes(self, cenario):
        _rodada(cenario, 1)
        _rodada(cenario, 2)

        resultado = ReproducibilityService().check(cenario["benchmark"])

        assert (resultado["run_a"], resultado["run_b"]) == (1, 2)


@pytest.mark.django_db
class TestRodadaIndisponivel:
    """Validação de API, distinta do gate de FR-013."""

    def test_rodada_inexistente(self, cenario):
        _rodada(cenario, 1)

        with pytest.raises(RunNotAvailableError):
            ReproducibilityService().check(cenario["benchmark"], 1, 99)

    def test_benchmark_com_uma_rodada_so_nao_tem_o_que_comparar(self, cenario):
        _rodada(cenario, 1)

        with pytest.raises(RunNotAvailableError):
            ReproducibilityService().check(cenario["benchmark"])

    def test_rodada_ainda_nao_concluida(self, cenario):
        _rodada(cenario, 1)
        _rodada(cenario, 2, status=ExecutionStatus.PENDING)

        with pytest.raises(RunNotAvailableError):
            ReproducibilityService().check(cenario["benchmark"], 1, 2)

    def test_rodada_sem_snapshot_nao_tem_como_ser_verificada(self, cenario):
        """Rodadas anteriores ao RNF-02 não têm configuração-base registrada."""
        _rodada(cenario, 1, snapshot=False)
        _rodada(cenario, 2)

        with pytest.raises(RunNotAvailableError):
            ReproducibilityService().check(cenario["benchmark"], 1, 2)

    def test_mesma_rodada_dos_dois_lados(self, cenario):
        _rodada(cenario, 1)

        with pytest.raises(RunNotAvailableError):
            ReproducibilityService().check(cenario["benchmark"], 1, 1)
