import docker
import time
import logging
from dataclasses import dataclass
from contextlib import contextmanager
from docker.errors import DockerException

logger = logging.getLogger(__name__)

@dataclass
class HardwareSimples:

    cpu: float          # exemplo: 0.5 = metade de um core
    memoria_mb: int     # exemplo: 256 MB
    permite_swap: bool = False

@dataclass
class ResultadoExecucao:
    container_id: str
    codigo_saida: int | None
    morreu_por_falta_de_memoria: bool
    logs: str
    tempo_execucao: float


# VERIFICAR SE DOCKER FUNCIONA

def docker_esta_rodando():
    try:
        client = docker.from_env()
        client.ping()
        return True
    except DockerException:
        return False


def obter_versao_docker():
    """RNF-02 (FR-005/FR-008): versão do Docker Engine do host, ou None
    quando não puder ser lida — quem chama marca o campo como
    indeterminado, nunca preenche um valor inventado."""
    try:
        versao = docker.from_env().version().get("Version")
        return versao if isinstance(versao, str) and versao else None
    except Exception as e:
        logger.warning("Não foi possível obter a versão do Docker: %s", e)
        return None

class ExecutorDeContainer:

    def __init__(self):
        if not docker_esta_rodando():
            raise Exception("Docker não está rodando no seu PC")
        self.client = docker.from_env()

    # CRIA E GERENCIA CONTAINER
   
    @contextmanager
    def rodar_container(self, imagem, perfil, comando=None):

        container = None
        inicio = time.time()

        try:
            # cria container com limite de CPU e RAM
            container = self.client.containers.run(
                image=imagem,
                command=comando,
                detach=True,

                # CPU (limite)
                nano_cpus=int(perfil.cpu * 1_000_000_000),

                # memória (limite)
                mem_limit=f"{perfil.memoria_mb}m",

                # swap (ou bloqueia se False)
                memswap_limit=f"{perfil.memoria_mb * 2}m"
                if perfil.permite_swap else f"{perfil.memoria_mb}m",
            )

            # entrega o container pra quem chamou
            yield container

        finally:
            # SEMPRE executa isso no final
            if container:
                try:
                    container.reload()

                    if container.status == "running":
                        container.stop()

                    container.remove(force=True)

                except Exception as e:
                    logger.warning(f"Erro ao limpar container: {e}")

                logger.info("Container finalizado")

    # CONTAINER DE LONGA DURAÇÃO (US-10): não espera saída, fica de pé
    # recebendo requisições (ex.: servidor Ollama restrito por perfil) até
    # ser explicitamente encerrado pelo `with`. Diferente de `rodar_container`,
    # que é para jobs one-shot que rodam um comando e terminam sozinhos.

    def _remover_container_por_nome(self, nome):
        # Idempotência: uma execução anterior interrompida pode ter deixado um
        # container com este nome. Remove antes de recriar pra evitar conflito
        # de nome ("Conflict. The container name ... is already in use").
        if not nome:
            return
        try:
            antigo = self.client.containers.get(nome)
        except docker.errors.NotFound:
            return
        except Exception as e:
            logger.warning(f"Não foi possível verificar container '{nome}': {e}")
            return
        try:
            antigo.remove(force=True)
            logger.info(f"Container remanescente '{nome}' removido antes de recriar.")
        except Exception as e:
            logger.warning(f"Falha ao remover container remanescente '{nome}': {e}")

    @contextmanager
    def iniciar_servico_restrito(
        self, imagem, perfil, portas=None, volumes=None, comando=None,
        name=None, network=None,
    ):

        container = None
        container_id = None

        self._remover_container_por_nome(name)

        try:
            container = self.client.containers.run(
                image=imagem,
                command=comando,
                detach=True,

                name=name,
                network=network,

                nano_cpus=int(perfil.cpu * 1_000_000_000),

                mem_limit=f"{perfil.memoria_mb}m",

                memswap_limit=f"{perfil.memoria_mb * 2}m"
                if perfil.permite_swap else f"{perfil.memoria_mb}m",

                ports=portas,
                volumes=volumes,
            )

            container.reload()
            container_id = container.id

            # US-11b (FR-004): log de início correlacionável por container_id
            # com o log de encerramento abaixo, pra permitir auditar que
            # nunca houve sobreposição entre containers restritos.
            logger.info(
                "Container restrito iniciado",
                extra={
                    "container_id": container_id,
                    "cpu": perfil.cpu,
                    "memoria_mb": perfil.memoria_mb,
                },
            )

            yield container

        finally:
            if container:
                try:
                    container.reload()

                    if container.status == "running":
                        container.stop()

                    container.remove(force=True)

                except Exception as e:
                    logger.warning(f"Erro ao limpar container de serviço restrito: {e}")

                logger.info(
                    "Container de serviço restrito finalizado",
                    extra={"container_id": container_id},
                )

    def obter_porta_publicada(self, container, porta_interna="11434/tcp", tentativas=5, intervalo_segundos=0.5):
        # Pequena retentativa: logo após o container subir, a stack de rede
        # do Docker (especialmente no Docker Desktop recém-iniciado) pode
        # levar um instante pra atribuir a porta publicada — validado
        # empiricamente durante a US-10 (condição de corrida real, não
        # hipotética).
        for tentativa in range(tentativas):
            container.reload()
            portas = container.attrs["NetworkSettings"]["Ports"].get(porta_interna)
            if portas:
                return portas[0]["HostPort"]
            if tentativa < tentativas - 1:
                time.sleep(intervalo_segundos)

        raise RuntimeError(
            f"Porta {porta_interna} não foi publicada para o container {container.id[:12]}."
        )

    # LÊ SE MORREU POR MEMÓRIA

    def verificou_oom(self, container):
        container.reload()
        return container.attrs["State"].get("OOMKilled", False)
    
    def esperar_e_coletar(self, container, perfil, inicio):

        resultado = container.wait()
        container.reload()

        logs = container.logs().decode(errors="ignore")

        oom = container.attrs["State"].get("OOMKilled", False)

        return ResultadoExecucao(
            container_id=container.id,
            codigo_saida=resultado.get("StatusCode"),
            morreu_por_falta_de_memoria=oom,
            logs=logs,
            tempo_execucao=time.time() - inicio
        )


def executar_tarefa(imagem, perfil, comando=None):

    executor = ExecutorDeContainer()

    with executor.rodar_container(imagem, perfil, comando) as container:

        resultado = executor.esperar_e_coletar(
            container,
            perfil,
            time.time()
        )

    return resultado