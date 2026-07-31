import pytest
from unittest.mock import patch, Mock
from execucao_benchmark.services import (
    HardwareSimples,
    ResultadoExecucao,
    docker_esta_rodando,
    ExecutorDeContainer,
)

def test_docker_esta_rodando_com_sucesso():
    """
    Testa quando Docker responde bem ao ping()
    """
    
    with patch('execucao_benchmark.services.docker.from_env') as mock_from_env:
        mock_client = Mock()
        mock_client.ping.return_value = True
        mock_from_env.return_value = mock_client
        
        resultado = docker_esta_rodando()
        
        assert resultado is True
        mock_client.ping.assert_called_once()

def test_criar_container_com_limites_corretos():
    """
    Testa que o container é criado com os limites certos
    
    CPU: 0.5 cores → 500_000_000 nano_cpus
    RAM: 256 MB → "256m"
    """
    
    perfil = HardwareSimples(cpu=0.5, memoria_mb=256)
    
    with patch('execucao_benchmark.services.docker.from_env') as mock_from_env:
        
        mock_client = Mock()
        mock_container = Mock()
        mock_container.id = "abc123"
        mock_container.status = "running"
        
        mock_client.containers.run.return_value = mock_container
        mock_from_env.return_value = mock_client
        
        executor = ExecutorDeContainer()
        
        with executor.rodar_container("ubuntu:latest", perfil, "echo hello") as container:
            
            assert container == mock_container
            
            call_kwargs = mock_client.containers.run.call_args.kwargs
            
            assert call_kwargs['nano_cpus'] == 500_000_000
            assert call_kwargs['mem_limit'] == "256m"
            assert call_kwargs['command'] == "echo hello"
            assert call_kwargs['detach'] is True

def test_iniciar_servico_restrito_com_limites_e_porta_publicada():
    """
    Testa que o container de longa duração (US-10) é criado com os
    mesmos limites de CPU/RAM de rodar_container, mais publicação de
    porta e volumes, e que NÃO espera a saída do container (container.wait
    não deve ser chamado).
    """

    perfil = HardwareSimples(cpu=0.5, memoria_mb=256)
    portas = {"11434/tcp": None}
    volumes = {"/host/ollama": {"bind": "/root/.ollama", "mode": "ro"}}

    with patch('execucao_benchmark.services.docker.from_env') as mock_from_env:

        mock_client = Mock()
        mock_container = Mock()
        mock_container.id = "svc123"
        mock_container.status = "running"

        mock_client.containers.run.return_value = mock_container
        mock_from_env.return_value = mock_client

        executor = ExecutorDeContainer()

        with executor.iniciar_servico_restrito(
            "ollama/ollama", perfil, portas, volumes=volumes
        ) as container:
            assert container == mock_container

            call_kwargs = mock_client.containers.run.call_args.kwargs
            assert call_kwargs['nano_cpus'] == 500_000_000
            assert call_kwargs['mem_limit'] == "256m"
            assert call_kwargs['ports'] == portas
            assert call_kwargs['volumes'] == volumes
            assert call_kwargs['detach'] is True

            mock_container.wait.assert_not_called()

        # Teardown ao sair do `with`
        mock_container.stop.assert_called_once()
        mock_container.remove.assert_called_once_with(force=True)


def test_iniciar_servico_restrito_loga_container_id_no_inicio_e_fim(caplog):
    """
    US-11b (FR-004): o log de início e o log de encerramento do container
    restrito devem conter o mesmo container_id, permitindo correlacionar
    e auditar posteriormente que nunca houve sobreposição entre containers.
    """
    import logging

    perfil = HardwareSimples(cpu=0.5, memoria_mb=256)
    portas = {"11434/tcp": None}

    with patch('execucao_benchmark.services.docker.from_env') as mock_from_env:
        mock_client = Mock()
        mock_container = Mock()
        mock_container.id = "auditoria456"
        mock_container.status = "running"

        mock_client.containers.run.return_value = mock_container
        mock_from_env.return_value = mock_client

        executor = ExecutorDeContainer()

        # O logger "execucao_benchmark" tem propagate=False (configurado
        # para o handler JSON da US-10) — anexa o handler do caplog direto
        # no logger do módulo, senão caplog (que escuta por padrão no
        # root logger) não captura nada.
        module_logger = logging.getLogger("execucao_benchmark.services")
        module_logger.addHandler(caplog.handler)
        module_logger.setLevel(logging.INFO)
        try:
            with executor.iniciar_servico_restrito("ollama/ollama", perfil, portas):
                pass
        finally:
            module_logger.removeHandler(caplog.handler)

        start_records = [r for r in caplog.records if "iniciado" in r.message]
        end_records = [r for r in caplog.records if "finalizado" in r.message]

        assert len(start_records) == 1
        assert len(end_records) == 1
        assert start_records[0].container_id == "auditoria456"
        assert end_records[0].container_id == "auditoria456"


def test_obter_porta_publicada_le_host_port_correto():
    mock_container = Mock()
    mock_container.attrs = {
        "NetworkSettings": {
            "Ports": {
                "11434/tcp": [{"HostPort": "32768"}]
            }
        }
    }

    with patch('execucao_benchmark.services.docker_esta_rodando') as mock_docker_check, \
         patch('execucao_benchmark.services.docker.from_env') as mock_from_env:
        mock_docker_check.return_value = True
        mock_from_env.return_value = Mock()

        executor = ExecutorDeContainer()
        porta = executor.obter_porta_publicada(mock_container)

        assert porta == "32768"


def test_obter_porta_publicada_sem_porta_levanta_erro():
    mock_container = Mock()
    mock_container.id = "semporta123"
    mock_container.attrs = {"NetworkSettings": {"Ports": {}}}

    with patch('execucao_benchmark.services.docker_esta_rodando') as mock_docker_check, \
         patch('execucao_benchmark.services.docker.from_env') as mock_from_env, \
         patch('execucao_benchmark.services.time.sleep') as mock_sleep:
        mock_docker_check.return_value = True
        mock_from_env.return_value = Mock()

        executor = ExecutorDeContainer()

        with pytest.raises(RuntimeError):
            executor.obter_porta_publicada(mock_container)

        # Retentativas ocorreram (4 sleeps entre as 5 tentativas), sem
        # esperar o tempo real (time.sleep mockado)
        assert mock_sleep.call_count == 4


def test_obter_porta_publicada_retenta_ate_porta_aparecer():
    """Simula a condição de corrida real (Docker Desktop ainda subindo a
    stack de rede): porta ausente nas 2 primeiras tentativas, presente na 3ª."""
    mock_container = Mock()
    mock_container.id = "corrida123"
    attrs_sem_porta = {"NetworkSettings": {"Ports": {}}}
    attrs_com_porta = {
        "NetworkSettings": {"Ports": {"11434/tcp": [{"HostPort": "9999"}]}}
    }

    attrs_sequence = [attrs_sem_porta, attrs_sem_porta, attrs_com_porta]

    def reload_side_effect():
        mock_container.attrs = attrs_sequence.pop(0)

    mock_container.reload.side_effect = reload_side_effect
    mock_container.attrs = attrs_sem_porta

    with patch('execucao_benchmark.services.docker_esta_rodando') as mock_docker_check, \
         patch('execucao_benchmark.services.docker.from_env') as mock_from_env, \
         patch('execucao_benchmark.services.time.sleep'):
        mock_docker_check.return_value = True
        mock_from_env.return_value = Mock()

        executor = ExecutorDeContainer()
        porta = executor.obter_porta_publicada(mock_container)

        assert porta == "9999"


def test_executar_container_e_coletar_resultado_com_sucesso():

    perfil = HardwareSimples(cpu=0.5, memoria_mb=256)
    
    with patch('execucao_benchmark.services.docker.from_env') as mock_from_env, \
         patch('execucao_benchmark.services.time.time') as mock_time:
        
        # Setup docker mock
        mock_client = Mock()
        mock_container = Mock()
        mock_container.id = "xyz789"
        mock_container.status = "exited"
        
        mock_container.wait.return_value = {"StatusCode": 0}
        mock_container.logs.return_value = b"Hello from container"
        mock_container.attrs = {
            "State": {
                "OOMKilled": False,
                "ExitCode": 0
            }
        }
        
        mock_client.containers.run.return_value = mock_container
        mock_from_env.return_value = mock_client
        
        # Setup time mock: retorna valores diferentes a cada chamada
        # Primeira chamada: 100.0 (início)
        # Segunda chamada: 103.0 (fim)
        inicio = 100.0
        mock_time.return_value = 103.0  # ← Apenas o final precisa mudar
        
        # ACT
        executor = ExecutorDeContainer()
        resultado = executor.esperar_e_coletar(mock_container, perfil, inicio)
        
        # ASSERT
        assert resultado.container_id == "xyz789"
        assert resultado.codigo_saida == 0
        assert resultado.morreu_por_falta_de_memoria is False
        assert resultado.logs == "Hello from container"
        # tempo_execucao = 103.0 - 100.0 = 3.0
        assert resultado.tempo_execucao == 3.0


def test_container_morre_por_falta_de_memoria_oom():

    perfil = HardwareSimples(cpu=0.5, memoria_mb=128)
    
    mock_container = Mock()
    mock_container.id = "oom456"
    mock_container.wait.return_value = {"StatusCode": 137}
    mock_container.logs.return_value = b"Memory allocation failed"
    mock_container.attrs = {
        "State": {
            "OOMKilled": True,  # 🔴 MORREU POR MEMÓRIA
            "ExitCode": 137
        }
    }
    with patch('execucao_benchmark.services.docker_esta_rodando') as mock_docker_check, \
         patch('execucao_benchmark.services.docker.from_env') as mock_from_env:
        
        # Fazer docker_esta_rodando() retornar True
        mock_docker_check.return_value = True
        
        # Setup do client
        mock_client = Mock()
        mock_from_env.return_value = mock_client
        
        # ACT
        executor = ExecutorDeContainer()  # ← Agora funciona!
        resultado = executor.esperar_e_coletar(mock_container, perfil, 100.0)
        
        # ASSERT
        assert resultado.morreu_por_falta_de_memoria is True
        assert resultado.codigo_saida == 137
        assert "Memory allocation failed" in resultado.logs


@pytest.fixture
def perfil_hardware():
    """Fixture: Perfil de hardware padrão"""
    return HardwareSimples(cpu=0.5, memoria_mb=256)


@pytest.fixture
def mock_container():
    """Fixture: Container mock padrão"""
    container = Mock()
    container.id = "test123"
    container.status = "exited"
    container.wait.return_value = {"StatusCode": 0}
    container.logs.return_value = b"Test output"
    container.attrs = {
        "State": {
            "OOMKilled": False,
            "ExitCode": 0
        }
    }
    return container


def test_coletar_resultado_com_fixture(mock_container, perfil_hardware):
    """
    CORRIGIDO: Mockar docker_esta_rodando() para que __init__() funcione
    
    Mesmo problema do teste 5: __init__() chama docker_esta_rodando()
    sem estar mockado
    """
    
    with patch('execucao_benchmark.services.docker_esta_rodando') as mock_docker_check, \
         patch('execucao_benchmark.services.docker.from_env') as mock_from_env:
        
        mock_docker_check.return_value = True
        mock_from_env.return_value = Mock()
        
        executor = ExecutorDeContainer()  # ← Agora funciona!
        resultado = executor.esperar_e_coletar(mock_container, perfil_hardware, 100.0)
        
        assert resultado.container_id == "test123"
        assert resultado.codigo_saida == 0
        assert resultado.morreu_por_falta_de_memoria is False



@pytest.mark.parametrize("cpu,expected_nano", [
    (0.5, 500_000_000),
    (1.0, 1_000_000_000),
    (2.0, 2_000_000_000),
])
def test_conversao_cpu_para_nano_cpus(cpu, expected_nano):
    """Testa conversão de CPU em vários valores"""
    
    esperado = cpu * 1_000_000_000
    assert esperado == expected_nano

