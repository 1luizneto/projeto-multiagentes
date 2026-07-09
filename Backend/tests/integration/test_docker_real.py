"""
Testes de integração com Docker real — requer Docker Desktop rodando.

Rodar com:
    pytest tests/integration/ -m integration -v
"""
import pytest
from execucao_benchmark.services import (
    HardwareSimples,
    ResultadoExecucao,
    docker_esta_rodando,
    ExecutorDeContainer,
    executar_tarefa,
)


pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def exige_docker():
    if not docker_esta_rodando():
        pytest.skip("Docker não está rodando nesta máquina")


def test_docker_acessivel():
    assert docker_esta_rodando() is True


def test_execucao_basica_alpine():
    """Container alpine com echo hello deve sair com código 0."""
    perfil = HardwareSimples(cpu=1.0, memoria_mb=128)
    resultado = executar_tarefa("alpine", perfil, "echo hello")

    assert isinstance(resultado, ResultadoExecucao)
    assert resultado.codigo_saida == 0
    assert resultado.morreu_por_falta_de_memoria is False
    assert "hello" in resultado.logs
    assert resultado.tempo_execucao > 0


def test_limites_cpu_baixo():
    """Perfil com CPU mínimo (0.5 core) ainda deve executar e sair normalmente."""
    perfil = HardwareSimples(cpu=0.5, memoria_mb=128)
    resultado = executar_tarefa("alpine", perfil, "echo cpu-ok")

    assert resultado.codigo_saida == 0
    assert "cpu-ok" in resultado.logs
    assert resultado.morreu_por_falta_de_memoria is False


def test_container_removido_apos_execucao():
    """Garante que o context manager limpa o container após execução."""
    import docker

    client = docker.from_env()
    perfil = HardwareSimples(cpu=0.5, memoria_mb=128)

    container_id = None
    executor = ExecutorDeContainer()

    with executor.rodar_container("alpine", perfil, "echo cleanup-test") as container:
        container_id = container.id

    # Após o bloco, o container não deve mais existir
    ids_ativos = [c.id for c in client.containers.list(all=True)]
    assert container_id not in ids_ativos


@pytest.mark.xfail(
    reason="Docker Desktop no Windows não enforça OOM via cgroup — válido apenas em Linux nativo"
)
def test_oom_kill_com_memoria_insuficiente():
    """
    Tenta forçar OOM alocando mais memória do que o limite permite.
    No Linux nativo o cgroup mata o processo; no Windows/Docker Desktop
    o enforcement não acontece e o container sai com código 0.
    """
    perfil = HardwareSimples(cpu=0.5, memoria_mb=8, permite_swap=False)

    resultado = executar_tarefa(
        "alpine",
        perfil,
        'sh -c "dd if=/dev/zero bs=1M count=64 | cat > /dev/null"',
    )

    saida_anormal = resultado.morreu_por_falta_de_memoria or resultado.codigo_saida != 0
    assert saida_anormal, (
        f"Esperava OOM ou erro, mas saiu com código {resultado.codigo_saida} "
        f"e oom={resultado.morreu_por_falta_de_memoria}"
    )
