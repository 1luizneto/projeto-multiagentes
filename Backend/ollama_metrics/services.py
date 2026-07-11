import logging
from dataclasses import dataclass
from typing import Any, Optional

from .models import OllamaMetric

logger = logging.getLogger("ollama_metrics")

NS_PER_SECOND = 1_000_000_000
NS_PER_MS = 1_000_000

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
) -> OllamaMetric:
    """
    Critério de aceite: cada repetição é registrada individualmente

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
    Registra várias repetições de uma vez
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