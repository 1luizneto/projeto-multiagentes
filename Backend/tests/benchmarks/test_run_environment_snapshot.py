"""RNF-02 (US2, T013): snapshot imutável do ambiente de cada rodada."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from benchmarks.models import BenchmarkConfig, GenerationParameters, RunEnvironmentSnapshot


@pytest.fixture
def benchmark(db):
    params = GenerationParameters.objects.create(temperature=0.0, seed=42)
    return BenchmarkConfig.objects.create(
        name="bench-snapshot", number_of_executions=3, generation_parameters=params
    )


def _criar(benchmark, run_number=1, **overrides):
    dados = {
        "benchmark": benchmark,
        "run_number": run_number,
        "docker_version": "27.3.1",
        "ollama_version": "0.6.2",
        "generation_parameters_snapshot": benchmark.generation_parameters.to_dict(),
    }
    dados.update(overrides)
    return RunEnvironmentSnapshot.objects.create(**dados)


@pytest.mark.django_db
class TestRunEnvironmentSnapshot:
    def test_cria_snapshot_com_versoes_e_parametros(self, benchmark):
        snapshot = _criar(benchmark)

        assert snapshot.docker_version == "27.3.1"
        assert snapshot.ollama_version == "0.6.2"
        assert snapshot.docker_version_determined is True
        assert snapshot.ollama_version_determined is True
        assert snapshot.generation_parameters_snapshot["seed"] == 42
        assert snapshot.captured_at is not None

    def test_versao_indeterminada_fica_explicita(self, benchmark):
        """FR-008: falha de captura vira None + flag False, nunca omitida."""
        snapshot = _criar(
            benchmark,
            docker_version=None,
            docker_version_determined=False,
            ollama_version=None,
            ollama_version_determined=False,
        )

        assert snapshot.docker_version is None
        assert snapshot.docker_version_determined is False
        assert snapshot.ollama_version is None
        assert snapshot.ollama_version_determined is False

    def test_uma_rodada_tem_um_unico_snapshot(self, benchmark):
        _criar(benchmark, run_number=1)

        with pytest.raises((IntegrityError, ValidationError)):
            with transaction.atomic():
                _criar(benchmark, run_number=1)

    def test_rodadas_diferentes_tem_snapshots_proprios(self, benchmark):
        _criar(benchmark, run_number=1)
        _criar(benchmark, run_number=2, ollama_version="0.6.3")

        assert benchmark.environment_snapshots.count() == 2

    def test_snapshot_e_imutavel_apos_persistido(self, benchmark):
        """FR-006: mesmo padrão de Value Object de BenchmarkConfiguration."""
        snapshot = _criar(benchmark)
        snapshot.ollama_version = "9.9.9"

        with pytest.raises(ValidationError):
            snapshot.save()

        snapshot.refresh_from_db()
        assert snapshot.ollama_version == "0.6.2"

    def test_parametros_nao_refletem_edicao_posterior_do_benchmark(self, benchmark):
        """C1 do /speckit-analyze: editar generation_parameters depois da
        rodada não altera o que foi registrado para ela."""
        snapshot = _criar(benchmark)

        params = benchmark.generation_parameters
        params.seed = 7
        params.save()

        snapshot.refresh_from_db()
        assert snapshot.generation_parameters_snapshot["seed"] == 42
