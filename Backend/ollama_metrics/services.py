import logging
import os
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable, Optional

import psutil

from .models import OllamaMetric, OrchestratorOverheadSample, ResourceUsageSample

try:
    import docker
except ImportError:  # docker é opcional pro fallback via psutil funcionar
    docker = None

logger = logging.getLogger("ollama_metrics")

NS_PER_SECOND = 1_000_000_000
NS_PER_MS = 1_000_000

# US-16b: cache em memória do tamanho em disco por modelo (não muda
# durante um benchmark, evita consultar o Ollama a cada repetição).
_MODEL_DISK_SIZE_CACHE: dict[str, int] = {}

CAMPOS_ESPERADOS = (
    "total_duration",
    "load_duration",
    "prompt_eval_count",
    "eval_count",
    "eval_duration",
)


@dataclass
class MetricasCalculadas:
    tokens_per_second: Optional[float]
    ttft_ms: Optional[float]
    has_missing_fields: bool


def extrair_campos_brutos(resposta_ollama: dict[str, Any]) -> dict[str, Any]:
    """
    Extrai os campos de duração/contagem da resposta da API Ollama.

    Critério de aceite: respostas com campos ausentes/null são tratadas
    sem quebrar a coleta -> aqui simplesmente viram None.
    """
    resposta_ollama = resposta_ollama or {}
    return {campo: resposta_ollama.get(campo) for campo in CAMPOS_ESPERADOS}


def calcular_metricas(campos: dict[str, Any]) -> MetricasCalculadas:
    """
    Calcula tokens/s e TTFT a partir dos campos brutos (em nanossegundos,
    que é a unidade usada pela API do Ollama).

    tokens/s = eval_count / (eval_duration em segundos)

    TTFT (aproximado, com os campos disponíveis na US) =
        total_duration - eval_duration, convertido para ms.
        Ou seja: tempo total menos o tempo gasto efetivamente gerando
        tokens = tempo de carregamento do modelo + avaliação do prompt,
        que é o que o usuário esperou antes do primeiro token sair.
    """
    faltando = any(campos.get(c) is None for c in CAMPOS_ESPERADOS)

    eval_count = campos.get("eval_count")
    eval_duration = campos.get("eval_duration")
    total_duration = campos.get("total_duration")

    tokens_per_second = None
    if eval_count is not None and eval_duration:
        try:
            tokens_per_second = eval_count / (eval_duration / NS_PER_SECOND)
        except (ZeroDivisionError, TypeError):
            tokens_per_second = None

    ttft_ms = None
    if total_duration is not None and eval_duration is not None:
        try:
            ttft_ms = (total_duration - eval_duration) / NS_PER_MS
            if ttft_ms < 0:
                logger.warning("TTFT calculado negativo (%.2f ms), descartando valor.", ttft_ms)
                ttft_ms = None
        except TypeError:
            ttft_ms = None

    return MetricasCalculadas(
        tokens_per_second=tokens_per_second,
        ttft_ms=ttft_ms,
        has_missing_fields=faltando,
    )


def registrar_repeticao(
    resposta_ollama: Optional[dict[str, Any]],
    model_name: str,
    repetition_number: int,
    execution_log=None,
    execution_id: Optional[str] = None,
    generated_response_text: str = "",       # NOVO
    model_disk_size_bytes: Optional[int] = None, 
) -> OllamaMetric:
    """
    Registra UMA repetição individual de chamada ao Ollama.

    Critério de aceite: cada repetição é registrada individualmente
    (não só o agregado) -> por isso essa função cria um OllamaMetric
    por chamada, e quem quiser o agregado calcula depois em cima disso.

    `execution_id` é o id da benchmarks.Execution (célula = model+prompt),
    usado pra cruzar com ResourceUsageSample (US-15) pela mesma chave.
    """
    if resposta_ollama is None:
        logger.warning(
            "Resposta do Ollama veio None (modelo=%s, rep=%s). Registrando com campos vazios.",
            model_name,
            repetition_number,
        )

    campos = extrair_campos_brutos(resposta_ollama)
    metricas = calcular_metricas(campos)

    metric = OllamaMetric.objects.create(
        execution_log=execution_log,
        execution_id=execution_id,
        model_name=model_name,
        repetition_number=repetition_number,
        total_duration_ns=campos["total_duration"],
        load_duration_ns=campos["load_duration"],
        prompt_eval_count=campos["prompt_eval_count"],
        eval_count=campos["eval_count"],
        eval_duration_ns=campos["eval_duration"],
        tokens_per_second=metricas.tokens_per_second,
        ttft_ms=metricas.ttft_ms,
        has_missing_fields=metricas.has_missing_fields,
        raw_response=resposta_ollama,
        generated_response_text=generated_response_text,     # NOVO
        model_disk_size_bytes=model_disk_size_bytes,  
    )

    if metricas.has_missing_fields:
        logger.warning(
            "Repetição %s do modelo %s foi salva com campos ausentes.",
            repetition_number,
            model_name,
        )

    return metric


def registrar_repeticoes_em_lote(
    respostas: list[dict[str, Any]],
    model_name: str,
    execution_log=None,
) -> list[OllamaMetric]:
    """
    Registra várias repetições de uma vez (ex: as N repostas de um
    benchmark rodado várias vezes para o mesmo modelo).
    """
    return [
        registrar_repeticao(
            resposta_ollama=resposta,
            model_name=model_name,
            repetition_number=i,
            execution_log=execution_log,
        )
        for i, resposta in enumerate(respostas, start=1)
    ]

def obter_tamanho_em_disco_do_modelo(ollama_service, model_name: str) -> Optional[int]:
    """
    Retorna o tamanho em disco (bytes) do modelo, consultando a lista de
    modelos instalados no Ollama (`ollama_service.list_models()`).

    Resultado é cacheado em memória por nome de modelo, já que o tamanho
    não muda durante a execução de um benchmark — evita uma chamada de
    rede extra a cada repetição.

    Não lança exceção: se o Ollama estiver indisponível ou o modelo não
    for encontrado, retorna None sem quebrar a coleta.
    """
    if model_name in _MODEL_DISK_SIZE_CACHE:
        return _MODEL_DISK_SIZE_CACHE[model_name]

    try:
        modelos = ollama_service.list_models()
        for modelo in modelos:
            nome_modelo = modelo.get("name") or modelo.get("model")
            if nome_modelo == model_name:
                tamanho = modelo.get("size")
                if tamanho is not None:
                    _MODEL_DISK_SIZE_CACHE[model_name] = tamanho
                return tamanho
    except Exception as e:
        logger.warning(
            "Não foi possível obter o tamanho em disco do modelo '%s': %s", model_name, e
        )

    return None


# =====================================================================
# US-15 — Coleta de RAM pico e CPU% durante a inferência
# =====================================================================

DEFAULT_SAMPLE_INTERVAL_SECONDS = 0.2  # 200ms: rápido o bastante pra pegar picos curtos

# Nome ou ID do container Docker do Ollama, se ele rodar containerizado.
# Se não for definido, o sampler cai automaticamente para psutil no host.
OLLAMA_CONTAINER_REF = os.environ.get("OLLAMA_CONTAINER_NAME")

OLLAMA_PROCESS_NAME_HINT = "ollama"
# US-16: limiares pra sinalizar amostra como suspeita de throttling térmico.
CPU_THROTTLING_CLOCK_RATIO_THRESHOLD = 0.7
CPU_THROTTLING_TEMPERATURE_THRESHOLD_C = 85.0

@dataclass
class AmostraRecurso:
    timestamp: float
    cpu_percent: Optional[float]
    ram_mb: Optional[float]
    cpu_freq_mhz: Optional[float] = None           
    temperature_celsius: Optional[float] = None   


@dataclass
class ResultadoAmostragem:
    peak_ram_mb: Optional[float]
    avg_cpu_percent: Optional[float]
    sample_count: int
    sampling_method: str
    samples: list[dict[str, Any]]
    avg_cpu_freq_mhz: Optional[float] = None          
    min_cpu_freq_mhz: Optional[float] = None          
    avg_temperature_celsius: Optional[float] = None   
    max_temperature_celsius: Optional[float] = None   
    throttling_suspected: bool = False                
    throttling_reason: str = ""       


def _ler_clock_e_temperatura() -> tuple[Optional[float], Optional[float]]:
    """
    Lê a frequência atual da CPU (MHz) e a temperatura (°C) do host,
    quando a plataforma expõe essas informações (US-16).
    Nunca lança exceção: em plataformas sem suporte (ex: psutil.
    sensors_temperatures() não existe no Windows), retorna None.
    """
    cpu_freq_mhz = None
    try:
        freq = psutil.cpu_freq()
        if freq is not None:
            cpu_freq_mhz = freq.current
    except Exception as e:
        logger.debug("Não foi possível ler o clock da CPU: %s", e)

    temperature_celsius = None
    try:
        sensores = psutil.sensors_temperatures()
        if sensores:
            leituras = [
                leitura.current
                for grupo in sensores.values()
                for leitura in grupo
                if leitura.current is not None
            ]
            if leituras:
                temperature_celsius = max(leituras)
    except AttributeError:
        logger.debug("psutil.sensors_temperatures() não é suportado nesta plataforma.")
    except Exception as e:
        logger.debug("Erro lendo temperatura da CPU: %s", e)

    return cpu_freq_mhz, temperature_celsius                


class ResourceSampler:
    """
    Amostra RAM e CPU% em um loop, numa thread separada, durante o tempo
    de vida de uma inferência.

    Estratégia de coleta, em ordem de preferência:
      1. `docker stats` do container do Ollama, se OLLAMA_CONTAINER_NAME
         (env var) estiver configurado e o container existir.
      2. `psutil`, medindo o(s) processo(s) do host cujo nome contenha
         "ollama".
      3. Se nada for encontrado, não quebra o benchmark — só retorna um
         resultado vazio (sampling_method="unavailable").
    """

    def __init__(
        self,
        interval_seconds: float = DEFAULT_SAMPLE_INTERVAL_SECONDS,
        container_ref: Optional[str] = None,
    ):
        self.interval = interval_seconds
        self.container_ref = container_ref or OLLAMA_CONTAINER_REF

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._samples: list[AmostraRecurso] = []
        self._sampling_method = ResourceUsageSample.SamplingMethod.UNAVAILABLE
        self._docker_container = None
        self._psutil_processes: list[psutil.Process] = []

    def start(self) -> None:
        self._samples = []
        self._stop_event.clear()
        self._sampling_method = self._resolve_target()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> ResultadoAmostragem:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=self.interval * 5)

        ram_values = [s.ram_mb for s in self._samples if s.ram_mb is not None]
        cpu_values = [s.cpu_percent for s in self._samples if s.cpu_percent is not None]
        freq_values = [s.cpu_freq_mhz for s in self._samples if s.cpu_freq_mhz is not None]
        temp_values = [s.temperature_celsius for s in self._samples if s.temperature_celsius is not None]

        avg_cpu_freq_mhz = (sum(freq_values) / len(freq_values)) if freq_values else None
        min_cpu_freq_mhz = min(freq_values) if freq_values else None
        avg_temperature_celsius = (sum(temp_values) / len(temp_values)) if temp_values else None
        max_temperature_celsius = max(temp_values) if temp_values else None

        throttling_suspected, throttling_reason = self._detectar_throttling(
            min_cpu_freq_mhz, max_temperature_celsius
        )

        return ResultadoAmostragem(
            peak_ram_mb=max(ram_values) if ram_values else None,
            avg_cpu_percent=(sum(cpu_values) / len(cpu_values)) if cpu_values else None,
            sample_count=len(self._samples),
            sampling_method=self._sampling_method,
            samples=[
                {
                    "t": s.timestamp,
                    "cpu": s.cpu_percent,
                    "ram_mb": s.ram_mb,
                    "cpu_freq_mhz": s.cpu_freq_mhz,
                    "temperature_celsius": s.temperature_celsius,
                }
                for s in self._samples
            ],
            avg_cpu_freq_mhz=avg_cpu_freq_mhz,
            min_cpu_freq_mhz=min_cpu_freq_mhz,
            avg_temperature_celsius=avg_temperature_celsius,
            max_temperature_celsius=max_temperature_celsius,
            throttling_suspected=throttling_suspected,
            throttling_reason=throttling_reason,
        )

    @staticmethod
    def _detectar_throttling(
        min_cpu_freq_mhz: Optional[float],
        max_temperature_celsius: Optional[float],
    ) -> tuple[bool, str]:
        """
        Critério de aceite (US-16): sinaliza amostras suspeitas de throttling.
        """
        motivos = []

        try:
            freq_info = psutil.cpu_freq()
            freq_max_nominal = freq_info.max if freq_info else None
        except Exception:
            freq_max_nominal = None

        if freq_max_nominal and min_cpu_freq_mhz is not None:
            if min_cpu_freq_mhz < freq_max_nominal * CPU_THROTTLING_CLOCK_RATIO_THRESHOLD:
                motivos.append("queda_de_clock")

        if max_temperature_celsius is not None and max_temperature_celsius >= CPU_THROTTLING_TEMPERATURE_THRESHOLD_C:
            motivos.append("temperatura_alta")

        return (len(motivos) > 0, ",".join(motivos))
    # --- resolução de qual fonte de métricas usar ---

    def _resolve_target(self) -> str:
        if docker is not None and self.container_ref:
            try:
                client = docker.from_env()
                self._docker_container = client.containers.get(self.container_ref)
                return ResourceUsageSample.SamplingMethod.DOCKER_STATS
            except Exception as e:
                logger.warning(
                    "Não foi possível localizar o container '%s' do Ollama (%s). "
                    "Caindo para amostragem via psutil no host.",
                    self.container_ref,
                    e,
                )

        try:
            self._psutil_processes = [
                p
                for p in psutil.process_iter(["name"])
                if p.info.get("name") and OLLAMA_PROCESS_NAME_HINT in p.info["name"].lower()
            ]
            if self._psutil_processes:
                # a primeira chamada de cpu_percent sempre retorna 0.0;
                # essa chamada "prime" evita que a primeira amostra real venha zerada.
                for p in self._psutil_processes:
                    try:
                        p.cpu_percent(None)
                    except psutil.Error:
                        pass
                return ResourceUsageSample.SamplingMethod.PSUTIL_HOST
        except Exception as e:
            logger.warning("Falha ao localizar o processo do Ollama via psutil: %s", e)

        logger.warning(
            "Nenhuma fonte de métricas de recursos disponível (nem Docker, nem processo local do Ollama)."
        )
        return ResourceUsageSample.SamplingMethod.UNAVAILABLE

    # --- loop de amostragem ---

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            amostra = self._coletar_uma()
            if amostra is not None:
                self._samples.append(amostra)
            self._stop_event.wait(self.interval)

    def _coletar_uma(self) -> Optional[AmostraRecurso]:
        agora = time.time()
        if self._sampling_method == ResourceUsageSample.SamplingMethod.DOCKER_STATS:
            return self._amostrar_docker(agora)
        if self._sampling_method == ResourceUsageSample.SamplingMethod.PSUTIL_HOST:
            return self._amostrar_psutil(agora)
        return None

    def _amostrar_docker(self, agora: float) -> Optional[AmostraRecurso]:
        try:
            stats = self._docker_container.stats(stream=False)
            mem_usage = stats.get("memory_stats", {}).get("usage")
            ram_mb = mem_usage / (1024 * 1024) if mem_usage is not None else None
            cpu_percent = self._calcular_cpu_percent_docker(stats)
            cpu_freq_mhz, temperature_celsius = _ler_clock_e_temperatura()
            return AmostraRecurso(
                timestamp=agora,
                cpu_percent=cpu_percent,
                ram_mb=ram_mb,
                cpu_freq_mhz=cpu_freq_mhz,
                temperature_celsius=temperature_celsius,
            )
        except Exception as e:
            logger.warning("Erro lendo docker stats do container do Ollama: %s", e)
            return None

    @staticmethod
    def _calcular_cpu_percent_docker(stats: dict) -> Optional[float]:
        """CPU% no mesmo formato que o `docker stats` mostra na CLI."""
        try:
            cpu_stats = stats["cpu_stats"]
            precpu_stats = stats["precpu_stats"]
            cpu_delta = cpu_stats["cpu_usage"]["total_usage"] - precpu_stats["cpu_usage"]["total_usage"]
            system_delta = cpu_stats["system_cpu_usage"] - precpu_stats["system_cpu_usage"]
            online_cpus = cpu_stats.get("online_cpus") or len(
                cpu_stats["cpu_usage"].get("percpu_usage") or [1]
            )
            if system_delta > 0 and cpu_delta > 0:
                return (cpu_delta / system_delta) * online_cpus * 100.0
        except (KeyError, ZeroDivisionError, TypeError):
            pass
        return None

    def _amostrar_psutil(self, agora: float) -> Optional[AmostraRecurso]:
        total_ram_mb = 0.0
        total_cpu = 0.0
        encontrou_algum = False

        for p in list(self._psutil_processes):
            try:
                total_ram_mb += p.memory_info().rss / (1024 * 1024)
                total_cpu += p.cpu_percent(None)
                encontrou_algum = True
            except psutil.NoSuchProcess:
                self._psutil_processes.remove(p)
            except psutil.Error as e:
                logger.warning("Erro lendo métricas de processo via psutil: %s", e)

        if not encontrou_algum:
            return None

        cpu_freq_mhz, temperature_celsius = _ler_clock_e_temperatura()
        return AmostraRecurso(
            timestamp=agora,
            cpu_percent=total_cpu,
            ram_mb=total_ram_mb,
            cpu_freq_mhz=cpu_freq_mhz,
            temperature_celsius=temperature_celsius,
        )


def medir_recursos_durante(
    func: Callable[..., Any],
    *args,
    interval_seconds: float = DEFAULT_SAMPLE_INTERVAL_SECONDS,
    container_ref: Optional[str] = None,
    **kwargs,
) -> tuple[Any, ResultadoAmostragem]:
    """
    Executa `func(*args, **kwargs)` enquanto amostra RAM/CPU em paralelo.

    Uso típico (dentro do _process_task do BenchmarkExecutor):

        resultado_ollama, amostragem = medir_recursos_durante(
            self.ollama.generate_response,
            model_name=task["model_name"],
            prompt=task["prompt_text"],
            options=options,
        )

    Retorna (resultado_da_func, ResultadoAmostragem). Se `func` levantar
    uma exceção, a amostragem é finalizada e a exceção é repropagada
    normalmente (quem chamou continua tratando retries como antes).
    """
    sampler = ResourceSampler(interval_seconds=interval_seconds, container_ref=container_ref)
    sampler.start()
    try:
        resultado_func = func(*args, **kwargs)
    finally:
        resultado_amostragem = sampler.stop()
    return resultado_func, resultado_amostragem


@contextmanager
def amostrar_recursos(
    interval_seconds: float = DEFAULT_SAMPLE_INTERVAL_SECONDS,
    container_ref: Optional[str] = None,
):
    """
    Alternativa em formato context manager, pra quando o código que roda
    a inferência não é uma função isolada e sim um bloco:

        with amostrar_recursos() as sampler:
            resposta = self.ollama.generate_response(...)
        resultado = sampler.resultado  # disponível após o `with`
    """
    sampler = ResourceSampler(interval_seconds=interval_seconds, container_ref=container_ref)
    sampler.start()
    sampler.resultado = None
    try:
        yield sampler
    finally:
        sampler.resultado = sampler.stop()


def registrar_amostragem_recursos(
    resultado: ResultadoAmostragem,
    execution_id: Optional[str] = None,
    model_name: str = "",
    repetition_number: Optional[int] = None,
    interval_seconds: float = DEFAULT_SAMPLE_INTERVAL_SECONDS,
    save_raw_samples: bool = False,
) -> ResourceUsageSample:
    """
    Persiste o resultado de uma amostragem, associado à célula (execution_id)
    e à repetição corretas (critério de aceite da US-15).
    """
    return ResourceUsageSample.objects.create(
        execution_id=execution_id,
        model_name=model_name,
        repetition_number=repetition_number,
        peak_ram_mb=resultado.peak_ram_mb,
        avg_cpu_percent=resultado.avg_cpu_percent,
        sample_count=resultado.sample_count,
        sampling_interval_ms=int(interval_seconds * 1000),
        sampling_method=resultado.sampling_method,
        avg_cpu_freq_mhz=resultado.avg_cpu_freq_mhz,           # NOVO
        min_cpu_freq_mhz=resultado.min_cpu_freq_mhz,           # NOVO
        avg_temperature_celsius=resultado.avg_temperature_celsius,   # NOVO
        max_temperature_celsius=resultado.max_temperature_celsius,   # NOVO
        throttling_suspected=resultado.throttling_suspected,   # NOVO
        throttling_reason=resultado.throttling_reason,         # NOVO
        raw_samples=resultado.samples if save_raw_samples else None,
    )


# =====================================================================
# RNF-01 -- Overhead do processo orquestrador
# =====================================================================

@dataclass
class ResultadoOverheadOrquestrador:
    peak_ram_mb: Optional[float]
    avg_cpu_percent: Optional[float]
    sample_count: int


class OrchestratorOverheadSampler:
    """
    Amostra CPU%/RSS do proprio processo orquestrador numa thread separada,
    durante uma inferencia. Ao contrario de ResourceSampler (US-15), nao ha
    ambiguidade de alvo: e sempre o processo atual. Se o processo nao puder
    ser lido, nao quebra a celula -- so devolve um resultado vazio.
    """

    def __init__(self, interval_seconds: float = DEFAULT_SAMPLE_INTERVAL_SECONDS):
        self.interval = interval_seconds
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._samples: list[AmostraRecurso] = []
        self._process: Optional[psutil.Process] = None

    def start(self) -> None:
        self._samples = []
        self._stop_event.clear()
        try:
            self._process = psutil.Process(os.getpid())
            # mesma chamada "prime" do ResourceSampler: a 1a leitura de
            # cpu_percent sempre volta 0.0.
            self._process.cpu_percent(None)
        except psutil.Error as e:
            logger.warning("Nao foi possivel amostrar o overhead do orquestrador: %s", e)
            self._process = None
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> ResultadoOverheadOrquestrador:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=self.interval * 5)

        ram_values = [s.ram_mb for s in self._samples if s.ram_mb is not None]
        cpu_values = [s.cpu_percent for s in self._samples if s.cpu_percent is not None]
        return ResultadoOverheadOrquestrador(
            peak_ram_mb=max(ram_values) if ram_values else None,
            avg_cpu_percent=(sum(cpu_values) / len(cpu_values)) if cpu_values else None,
            sample_count=len(self._samples),
        )

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            amostra = self._coletar_uma()
            if amostra is not None:
                self._samples.append(amostra)
            self._stop_event.wait(self.interval)

    def _coletar_uma(self) -> Optional[AmostraRecurso]:
        if self._process is None:
            return None
        try:
            return AmostraRecurso(
                timestamp=time.time(),
                cpu_percent=self._process.cpu_percent(None),
                ram_mb=self._process.memory_info().rss / (1024 * 1024),
            )
        except psutil.Error as e:
            logger.warning("Erro lendo metricas do processo orquestrador: %s", e)
            return None


def medir_overhead_orquestrador_durante(
    func: Callable[..., Any],
    *args,
    interval_seconds: float = DEFAULT_SAMPLE_INTERVAL_SECONDS,
    **kwargs,
) -> tuple[Any, ResultadoOverheadOrquestrador]:
    """
    Espelha medir_recursos_durante, mas mede o processo orquestrador.
    Compoe com ele sem chamar a inferencia duas vezes:

        (res, amostragem), overhead = medir_overhead_orquestrador_durante(
            medir_recursos_durante, svc.generate_response, ...
        )
    """
    sampler = OrchestratorOverheadSampler(interval_seconds=interval_seconds)
    sampler.start()
    try:
        resultado_func = func(*args, **kwargs)
    finally:
        resultado_amostragem = sampler.stop()
    return resultado_func, resultado_amostragem


def registrar_amostragem_overhead_orquestrador(
    resultado: ResultadoOverheadOrquestrador,
    execution_id: Optional[str] = None,
    repetition_number: Optional[int] = None,
    interval_seconds: float = DEFAULT_SAMPLE_INTERVAL_SECONDS,
) -> OrchestratorOverheadSample:
    return OrchestratorOverheadSample.objects.create(
        execution_id=execution_id,
        repetition_number=repetition_number,
        peak_ram_mb=resultado.peak_ram_mb,
        avg_cpu_percent=resultado.avg_cpu_percent,
        sample_count=resultado.sample_count,
        sampling_interval_ms=int(interval_seconds * 1000),
    )


def calcular_overhead_orquestrador_percentual(
    sample: Optional[OrchestratorOverheadSample],
    hardware_profile,
    threshold_percent: Optional[float] = None,
) -> dict[str, Any]:
    """
    FR-003/FR-004: overhead como % do orcamento de CPU/RAM do perfil da
    celula, e se ultrapassa o limiar aceitavel. Calculado em leitura, nao
    persistido. Os tres campos voltam None quando nao ha amostra ou quando
    o perfil da celula foi excluido depois (Execution.hardware_profile e
    on_delete=SET_NULL, US-03) -- nunca divisao por perfil ausente.
    """
    vazio = {"cpu_budget_percent": None, "ram_budget_percent": None, "threshold_exceeded": None}
    if sample is None or hardware_profile is None:
        return vazio

    if threshold_percent is None:
        from django.conf import settings

        threshold_percent = getattr(settings, "ORCHESTRATOR_OVERHEAD_THRESHOLD_PERCENT", 5.0)

    cpu_budget_percent = None
    if sample.avg_cpu_percent is not None and hardware_profile.vcpus:
        cpu_budget_percent = sample.avg_cpu_percent / (hardware_profile.vcpus * 100) * 100

    ram_budget_percent = None
    if sample.peak_ram_mb is not None and hardware_profile.ram_mb:
        ram_budget_percent = sample.peak_ram_mb / hardware_profile.ram_mb * 100

    percentuais = [p for p in (cpu_budget_percent, ram_budget_percent) if p is not None]
    if not percentuais:
        return vazio

    return {
        "cpu_budget_percent": cpu_budget_percent,
        "ram_budget_percent": ram_budget_percent,
        "threshold_exceeded": max(percentuais) > threshold_percent,
    }



def agregar_overhead_orquestrador(
    samples: list[OrchestratorOverheadSample],
    hardware_profile,
) -> Optional[dict[str, Any]]:
    """
    Monta o bloco `orchestrator_overhead` exposto em resultados/exportacao
    (contracts/overhead-e-versoes.md) a partir de uma ou mais amostras --
    uma por execucao no export, N execucoes de uma celula em resultados.
    CPU% e a media das medias; RAM e o maior pico. Retorna None (bloco
    inteiro, nunca campos zerados) quando nenhuma amostra tem dado util.
    """
    cpu_values = [s.avg_cpu_percent for s in samples if s.avg_cpu_percent is not None]
    ram_values = [s.peak_ram_mb for s in samples if s.peak_ram_mb is not None]
    if not cpu_values and not ram_values:
        return None

    agregado = OrchestratorOverheadSample(
        avg_cpu_percent=(sum(cpu_values) / len(cpu_values)) if cpu_values else None,
        peak_ram_mb=max(ram_values) if ram_values else None,
        sample_count=sum(s.sample_count for s in samples),
    )
    return {
        "avg_cpu_percent": agregado.avg_cpu_percent,
        "peak_ram_mb": agregado.peak_ram_mb,
        **calcular_overhead_orquestrador_percentual(agregado, hardware_profile),
        "sample_count": agregado.sample_count,
    }
