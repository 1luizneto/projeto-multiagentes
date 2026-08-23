import logging
import os
import threading
import time
from contextlib import contextmanager

import docker
from docker.errors import NotFound

from benchmarks.services.ollama_service import OllamaService

logger = logging.getLogger(__name__)

MANAGER_NAME = "ollama-images-manager"

# Serializa as operações de instalar/remover: o manager é único (nome fixo) e o
# volume é compartilhado, então duas operações simultâneas se atrapalhariam.
# Observação: o lock é por processo (gunicorn tem múltiplos workers) — para a
# gestão manual de modelos (baixa concorrência) é suficiente; a remoção do
# container remanescente por nome protege o caso de sobreposição entre workers.
_manager_lock = threading.Lock()


class OnDemandModelManager:
    """Levanta o `ollama-images-manager` sob demanda (só para pull/remover/
    provisionar), na rede e volume compartilhados do compose, e o derruba ao
    fim. Nenhum GET depende dele."""

    def __init__(self):
        self.client = docker.from_env()
        self.network = os.environ.get("BENCH_NETWORK", "edge-net")
        self.volume = os.environ.get("OLLAMA_MODELS_VOLUME", "ollama_models")
        self.url = f"http://{MANAGER_NAME}:11434"

    def _remover_remanescente(self):
        try:
            self.client.containers.get(MANAGER_NAME).remove(force=True)
            logger.info("Container manager remanescente removido antes de subir.")
        except NotFound:
            return
        except Exception as e:
            logger.warning(f"Falha ao remover manager remanescente: {e}")

    @contextmanager
    def up(self, ready_timeout: int = 90):
        """Context manager: sobe o manager, espera ficar pronto, entrega um
        OllamaService apontado nele e garante o teardown no final."""
        with _manager_lock:
            self._remover_remanescente()
            container = self.client.containers.run(
                image="ollama/ollama",
                name=MANAGER_NAME,
                network=self.network,
                detach=True,
                volumes={self.volume: {"bind": "/root/.ollama", "mode": "rw"}},
            )
            logger.info("ollama-images-manager iniciado sob demanda.")
            try:
                svc = OllamaService(host=self.url)
                deadline = time.time() + ready_timeout
                while time.time() < deadline:
                    if svc.test_connection():
                        break
                    time.sleep(1)
                else:
                    raise RuntimeError(
                        "ollama-images-manager não ficou pronto a tempo"
                        f" ({ready_timeout}s)."
                    )
                yield svc
            finally:
                try:
                    container.reload()
                    if container.status == "running":
                        container.stop()
                    container.remove(force=True)
                    logger.info("ollama-images-manager derrubado após a operação.")
                except Exception as e:
                    logger.warning(f"Falha ao derrubar o manager: {e}")
