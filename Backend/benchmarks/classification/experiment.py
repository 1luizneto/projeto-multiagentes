"""Montagem do benchmark de classificação sobre o executor existente.

Não há um executor novo: o experimento vira um `BenchmarkConfig` comum
(modelos × perfil × prompts com gabarito), executado pelo
`BenchmarkExecutor` de sempre, com containers restritos, cold/warm start,
timeout e registro de falhas. Aqui só fixamos a configuração e criamos um
prompt por item da amostra.
"""

import logging
import time
from pathlib import Path
from typing import Any, Callable, Iterable

from django.db import transaction

from benchmarks.models import BenchmarkConfig, GenerationParameters, SlmModel, TextPrompt
from hardware_profiles.models import HardwareProfile

from .dataset import DEFAULT_SAMPLE_PATH, file_sha256, read_sample, render_prompt, select_balanced_subset
from .labels import LABELS

logger = logging.getLogger(__name__)

# Mesma quantização (Q4_K_M) para os três modelos: as tags padrão do Ollama
# misturam Q8_0 (llama3.2:1b), Q4_K_M (qwen2.5:1.5b) e Q4_0 (gemma2:2b), o
# que confundiria a comparação de qualidade, RAM e latência.
DEFAULT_QUANTIZATION = "q4_K_M"
DEFAULT_MODELS = (
    "llama3.2:1b-instruct-q4_K_M",
    "qwen2.5:1.5b-instruct-q4_K_M",
    "gemma2:2b-instruct-q4_K_M",
)
DEFAULT_PROFILE = "2cpu-4gb"
DEFAULT_TIMEOUT_SECONDS = 120

# Configuração de geração fixa para todos os modelos. temperature=0 + seed
# deixam a saída determinística (dado o mesmo modelo/versão). num_predict
# curto: a resposta esperada é uma palavra; limitar evita que um modelo
# "tagarela" gaste segundos gerando texto que não muda a classificação (e
# deixa o custo comparável entre modelos).
GENERATION_SETTINGS: dict[str, Any] = {
    "temperature": 0.0,
    "seed": 42,
    "num_ctx": 2048,
    "num_predict": 10,
    "top_k": 40,
    "top_p": 0.9,
    "repeat_penalty": 1.1,
}

PROMPT_LABEL_PREFIX = "b2w-"


def split_model_ref(ref: str) -> tuple[str, str]:
    if ":" in ref:
        name, tag = ref.split(":", 1)
        return name, tag
    return ref, "latest"


def missing_models(refs: Iterable[str]) -> list[str]:
    """Referências sem `SlmModel` instalado no SQLite."""
    faltando = []
    for ref in refs:
        name, tag = split_model_ref(ref)
        if not SlmModel.objects.filter(name=name, tag=tag, is_downloaded=True).exists():
            faltando.append(ref)
    return faltando


PULL_ATTEMPTS = 5
PULL_BACKOFF_SECONDS = 5.0


def pull_with_retry(
    svc,
    ref: str,
    attempts: int = PULL_ATTEMPTS,
    backoff_seconds: float = PULL_BACKOFF_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Baixa um modelo tentando de novo quando a conexão cai no meio.

    O Ollama guarda as partes já baixadas e retoma de onde parou, então uma
    nova tentativa não recomeça do zero. Em redes instáveis (Wi-Fi público,
    VPN) o pull costuma falhar com `EOF` ou "peer closed connection"; sem
    retry, isso derrubava o setup do benchmark inteiro.
    """
    for attempt in range(1, attempts + 1):
        try:
            for _ in svc.pull_model(ref):
                pass
            return
        except Exception as e:  # noqa: BLE001 — qualquer erro de rede é retentável
            if attempt == attempts:
                raise
            wait = backoff_seconds * attempt
            logger.warning("Pull de %s falhou (%s); tentativa %d de %d em %.0f s", ref, e, attempt + 1, attempts, wait)
            sleep(wait)


def provision_models(refs: Iterable[str]) -> None:
    """Baixa e registra os modelos que faltam (sobe o manager sob demanda)."""
    from benchmarks.services import ModelFactory, OnDemandModelManager

    refs = list(refs)
    if not refs:
        return
    with OnDemandModelManager().up() as svc:
        for ref in refs:
            if not svc.verify_model(ref):
                logger.info("Baixando modelo %s", ref)
                pull_with_retry(svc, ref)
            ModelFactory(ollama_service=svc).create_ollama_model(ref)


def is_classification_benchmark(benchmark: BenchmarkConfig) -> bool:
    prompts = list(benchmark.prompts.all())
    return bool(prompts) and all(
        p.label.startswith(PROMPT_LABEL_PREFIX) and p.expected_response in LABELS
        for p in prompts
    )


@transaction.atomic
def create_classification_benchmark(
    name: str,
    model_refs: Iterable[str] = DEFAULT_MODELS,
    profile_name: str = DEFAULT_PROFILE,
    limit: int | None = None,
    sample_path: Path = DEFAULT_SAMPLE_PATH,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    generation_overrides: dict[str, Any] | None = None,
    ensure_models: Callable[[list[str]], None] | None = provision_models,
) -> BenchmarkConfig:
    """Cria o benchmark: 1 prompt por item da amostra, 1 repetição por item.

    Uma repetição basta para qualidade (temperature=0 → mesma resposta) e
    dá centenas de amostras warm de latência por modelo. `ensure_models`
    provisiona modelos ausentes; passe None para exigir que já existam.
    """
    model_refs = list(model_refs)
    if not 1 <= len(model_refs) <= 3:
        raise ValueError("Informe de 1 a 3 modelos.")
    if BenchmarkConfig.objects.filter(name=name).exists():
        raise ValueError(f"Já existe um benchmark chamado '{name}'.")

    faltando = missing_models(model_refs)
    if faltando:
        if ensure_models is None:
            raise ValueError(f"Modelos não instalados: {', '.join(faltando)}")
        ensure_models(faltando)
        ainda_faltando = missing_models(faltando)
        if ainda_faltando:
            raise ValueError(f"Não foi possível instalar: {', '.join(ainda_faltando)}")

    try:
        profile = HardwareProfile.objects.get(name=profile_name)
    except HardwareProfile.DoesNotExist as e:
        raise ValueError(
            f"Perfil de hardware '{profile_name}' não existe."
            " Rode `python manage.py seed_hardware_profiles` ou crie o perfil."
        ) from e

    items = select_balanced_subset(read_sample(sample_path), limit)

    settings = {**GENERATION_SETTINGS, **(generation_overrides or {})}
    params = GenerationParameters.objects.create(**settings)
    benchmark = BenchmarkConfig.objects.create(
        name=name,
        description=(
            f"Sprint 03 — classificação de sentimento B2W-Reviews01:"
            f" {len(items)} avaliações ({Path(sample_path).name},"
            f" sha256 {file_sha256(sample_path)[:12]}), rótulos"
            f" {'/'.join(LABELS)}."
        ),
        number_of_executions=1,
        timeout_seconds=timeout_seconds,
        generation_parameters=params,
    )
    for ref in model_refs:
        name_, tag = split_model_ref(ref)
        benchmark.slm_models.add(SlmModel.objects.get(name=name_, tag=tag))
    benchmark.validate_models_limit()
    benchmark.hardware_profiles.add(profile)

    TextPrompt.objects.bulk_create(
        [
            TextPrompt(
                benchmark_config=benchmark,
                label=item.id,
                text=render_prompt(item.text),
                expected_response=item.label,
            )
            for item in items
        ]
    )
    return benchmark


def capture_model_details(models: Iterable[SlmModel]) -> dict[str, dict[str, Any]]:
    """Quantização/formato/tamanho de cada modelo via `ollama show`.

    O SQLite guarda só nome, tag e digest; a quantização é lida do próprio
    Ollama para entrar no manifesto da rodada. Não-fatal: em caso de erro,
    o manifesto registra o motivo em vez de inventar valores.
    """
    from benchmarks.services import OnDemandModelManager

    models = list(models)
    details: dict[str, dict[str, Any]] = {}
    try:
        with OnDemandModelManager().up() as svc:
            for model in models:
                ref = model.get_ollama_reference()
                try:
                    info = svc.get_model_info(ref)
                    if hasattr(info, "model_dump"):
                        info = info.model_dump()
                    d = info.get("details") or {}
                    details[ref] = {
                        "format": d.get("format"),
                        "family": d.get("family"),
                        "parameter_size": d.get("parameter_size"),
                        "quantization_level": d.get("quantization_level"),
                    }
                except Exception as e:  # noqa: BLE001
                    details[ref] = {"erro": str(e)}
    except Exception as e:  # noqa: BLE001
        logger.warning("Não foi possível ler detalhes dos modelos: %s", e)
        for model in models:
            details.setdefault(model.get_ollama_reference(), {"erro": str(e)})
    return details
