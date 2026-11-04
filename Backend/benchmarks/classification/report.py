"""Relatório CSV da rodada de classificação.

Gera 4 arquivos por rodada:
- `execucoes.csv`: uma linha por execução (item × modelo × perfil), com a
  resposta bruta, o rótulo extraído e as métricas de desempenho.
- `resumo.csv`: uma linha por modelo × perfil, com qualidade (acurácia, F1)
  e desempenho, separando inferência warm (modelo já carregado) do cold
  start (que inclui o carregamento).
- `confusao.csv`: matriz de confusão em formato longo.
- `manifesto.json`: tudo o que foi fixado na rodada (amostra, prompt,
  parâmetros de geração, versões, quantização) para reprodução.
"""

import csv
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from benchmarks.models import BenchmarkConfig, ExecutionStatus, RunEnvironmentSnapshot
from ollama_metrics.models import OllamaMetric, ResourceUsageSample

from .dataset import DEFAULT_SAMPLE_PATH, PROMPT_TEMPLATE, file_sha256
from .labels import INVALID_LABEL, LABELS, normalize_prediction
from .metrics import classification_metrics

EXECUTION_FIELDS = (
    "run_number",
    "modelo",
    "perfil",
    "item_id",
    "rotulo_referencia",
    "status",
    "erro",
    "resposta_bruta",
    "rotulo_previsto",
    "acertou",
    "cold_start",
    "latencia_s",
    "total_duration_ms",
    "load_duration_ms",
    "prompt_tokens",
    "tokens_gerados",
    "tokens_por_s",
    "ttft_ms",
    "pico_ram_mb",
    "cpu_medio_pct",
)

SUMMARY_FIELDS = (
    "modelo",
    "perfil",
    "quantizacao",
    "parametros",
    "digest",
    "itens",
    "concluidas",
    "falhas",
    "timeouts",
    "outras",
    "respostas_invalidas",
    "taxa_invalidas",
    "acuracia",
    "acuracia_sobre_total",
    "f1_macro",
    *(f"f1_{label}" for label in LABELS),
    "n_warm",
    "latencia_warm_mediana_s",
    "latencia_warm_p95_s",
    "tokens_por_s_warm_mediana",
    "n_cold",
    "latencia_cold_media_s",
    "carregamento_cold_medio_ms",
    "pico_ram_mb_max",
    "cpu_medio_pct",
)


def _ns_to_ms(value: int | None) -> float | None:
    return round(value / 1e6, 2) if value is not None else None


def _round(value: float | None, digits: int = 4) -> float | None:
    return round(value, digits) if value is not None else None


def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    return statistics.quantiles(values, n=20, method="inclusive")[18]


def _latest_by_execution(queryset) -> dict[str, Any]:
    """Último registro por execution_id (retentativas geram mais de um)."""
    latest: dict[str, Any] = {}
    for obj in queryset.order_by("created_at"):
        latest[obj.execution_id] = obj
    return latest


def build_execution_rows(benchmark: BenchmarkConfig) -> list[dict[str, Any]]:
    executions = list(
        benchmark.current_run_executions.select_related("model", "hardware_profile", "prompt")
        .order_by("hardware_profile__name", "model__name", "model__tag", "prompt__label")
    )
    ids = [str(e.id) for e in executions]
    metrics = _latest_by_execution(OllamaMetric.objects.filter(execution_id__in=ids))
    resources = _latest_by_execution(ResourceUsageSample.objects.filter(execution_id__in=ids))

    rows = []
    for e in executions:
        m = metrics.get(str(e.id))
        r = resources.get(str(e.id))
        completed = e.status == ExecutionStatus.COMPLETED
        predicted = normalize_prediction(e.generated_response) if completed else None
        rows.append(
            {
                "run_number": e.run_number,
                "modelo": e.model.get_ollama_reference(),
                "perfil": e.hardware_profile.name if e.hardware_profile else None,
                "item_id": e.prompt.label,
                "rotulo_referencia": e.prompt.expected_response,
                "status": e.status,
                "erro": e.error or "",
                "resposta_bruta": (e.generated_response or "") if completed else "",
                "rotulo_previsto": (predicted or INVALID_LABEL) if completed else "",
                "acertou": (predicted == e.prompt.expected_response) if completed else "",
                "cold_start": e.is_cold_start if completed else "",
                "latencia_s": e.response_time if completed else None,
                "total_duration_ms": _ns_to_ms(m.total_duration_ns) if m else None,
                "load_duration_ms": _ns_to_ms(m.load_duration_ns) if m else None,
                "prompt_tokens": m.prompt_eval_count if m else None,
                "tokens_gerados": m.eval_count if m else None,
                "tokens_por_s": _round(m.tokens_per_second, 2) if m else None,
                "ttft_ms": _round(m.ttft_ms, 2) if m else None,
                "pico_ram_mb": _round(r.peak_ram_mb, 1) if r else None,
                "cpu_medio_pct": _round(r.avg_cpu_percent, 1) if r else None,
            }
        )
    return rows


def build_summary(
    rows: list[dict[str, Any]],
    model_details: dict[str, dict[str, Any]] | None = None,
    digests: dict[str, str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Agrega as linhas de execução por modelo × perfil.

    Qualidade é calculada sobre as execuções concluídas (resposta inválida
    conta como erro). `acuracia_sobre_total` divide pelo total de itens,
    tratando falhas/timeouts também como erro — a visão mais conservadora.
    """
    model_details = model_details or {}
    digests = digests or {}
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault((row["modelo"], row["perfil"]), []).append(row)

    summary, confusion_rows = [], []
    for (modelo, perfil), group in groups.items():
        done = [r for r in group if r["status"] == ExecutionStatus.COMPLETED]
        y_true = [r["rotulo_referencia"] for r in done]
        y_pred = [r["rotulo_previsto"] if r["rotulo_previsto"] != INVALID_LABEL else None for r in done]
        q = classification_metrics(y_true, y_pred)

        warm = [r for r in done if r["cold_start"] is False]
        cold = [r for r in done if r["cold_start"] is True]
        warm_lat = [r["latencia_s"] for r in warm if r["latencia_s"] is not None]
        warm_tps = [r["tokens_por_s"] for r in warm if r["tokens_por_s"] is not None]
        cold_lat = [r["latencia_s"] for r in cold if r["latencia_s"] is not None]
        cold_load = [r["load_duration_ms"] for r in cold if r["load_duration_ms"] is not None]
        ram = [r["pico_ram_mb"] for r in done if r["pico_ram_mb"] is not None]
        cpu = [r["cpu_medio_pct"] for r in done if r["cpu_medio_pct"] is not None]

        failed = sum(1 for r in group if r["status"] == ExecutionStatus.FAILED)
        timeouts = sum(1 for r in group if r["status"] == ExecutionStatus.TIMEOUT)
        detail = model_details.get(modelo, {})

        summary.append(
            {
                "modelo": modelo,
                "perfil": perfil,
                "quantizacao": detail.get("quantization_level"),
                "parametros": detail.get("parameter_size"),
                "digest": digests.get(modelo),
                "itens": len(group),
                "concluidas": len(done),
                "falhas": failed,
                "timeouts": timeouts,
                "outras": len(group) - len(done) - failed - timeouts,
                "respostas_invalidas": q["invalid"],
                "taxa_invalidas": _round(q["invalid_rate"]),
                "acuracia": _round(q["accuracy"]),
                "acuracia_sobre_total": _round(q["correct"] / len(group)) if group else None,
                "f1_macro": _round(q["macro_f1"]),
                **{f"f1_{label}": _round(q["per_class"][label]["f1"]) for label in LABELS},
                "n_warm": len(warm),
                "latencia_warm_mediana_s": _round(_median(warm_lat)),
                "latencia_warm_p95_s": _round(_p95(warm_lat)),
                "tokens_por_s_warm_mediana": _round(_median(warm_tps), 2),
                "n_cold": len(cold),
                "latencia_cold_media_s": _round(_mean(cold_lat)),
                "carregamento_cold_medio_ms": _round(_mean(cold_load), 2),
                "pico_ram_mb_max": max(ram) if ram else None,
                "cpu_medio_pct": _round(_mean(cpu), 1),
            }
        )
        for true_label, preds in q["confusion"].items():
            for pred_label, count in preds.items():
                confusion_rows.append(
                    {
                        "modelo": modelo,
                        "perfil": perfil,
                        "rotulo_referencia": true_label,
                        "rotulo_previsto": pred_label,
                        "quantidade": count,
                    }
                )
    summary.sort(key=lambda s: (s["perfil"] or "", -(s["f1_macro"] or 0)))
    return summary, confusion_rows


def build_manifest(
    benchmark: BenchmarkConfig,
    model_details: dict[str, dict[str, Any]] | None = None,
    sample_path: Path = DEFAULT_SAMPLE_PATH,
) -> dict[str, Any]:
    first_prompt = benchmark.prompts.order_by("label").first()
    models = list(benchmark.slm_models.all())
    return {
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "benchmark": {
            "id": str(benchmark.id),
            "nome": benchmark.name,
            "status": benchmark.status,
            "run_number": benchmark.current_run_number,
            "repeticoes_por_item": benchmark.number_of_executions,
            "timeout_s": benchmark.timeout_seconds,
        },
        "dataset": {
            "arquivo": Path(sample_path).name,
            "sha256": file_sha256(sample_path) if Path(sample_path).exists() else None,
            "itens_no_benchmark": benchmark.prompts.count(),
            "rotulos": list(LABELS),
            "fonte": "B2W-Reviews01 (B2W Digital), CC BY-NC-SA 4.0",
        },
        "prompt": {
            "template": PROMPT_TEMPLATE,
            "exemplo_renderizado": first_prompt.text if first_prompt else None,
        },
        "parametros_geracao": benchmark.generation_parameters.get_ollama_payload(),
        "perfis_hardware": [
            {"nome": p.name, "vcpus": p.vcpus, "ram_mb": p.ram_mb}
            for p in benchmark.hardware_profiles.all()
        ],
        "modelos": [
            {
                "referencia": m.get_ollama_reference(),
                "digest": m.exact_version or None,
                **(model_details or {}).get(m.get_ollama_reference(), {}),
            }
            for m in models
        ],
        "ambiente": RunEnvironmentSnapshot.environment_block(benchmark),
        "regras": {
            "normalizacao": (
                "rótulo = único radical encontrado na resposta (posit/neutr/negat,"
                " sem acentos, PT ou EN); nenhum ou mais de um rótulo = inválido"
            ),
            "acuracia": "sobre execuções concluídas; resposta inválida conta como erro",
            "acuracia_sobre_total": "sobre todos os itens; falha/timeout também contam como erro",
            "warm_vs_cold": (
                "cold = primeira inferência bem-sucedida do modelo no container do perfil"
                " (inclui carregamento); warm = modelo já residente"
            ),
        },
    }


def _write_csv(path: Path, fields: tuple[str, ...] | list[str], rows: list[dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fields), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in fields})


def write_report(
    benchmark: BenchmarkConfig,
    out_dir: Path,
    model_details: dict[str, dict[str, Any]] | None = None,
    run_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gera os 4 arquivos em `out_dir` e devolve o resumo (para imprimir).

    `model_details` (quantização etc.) e `run_info` (ex.: duração da rodada)
    vêm da execução; ao reexportar sem eles, reaproveita o que estiver no
    `manifesto.json` já existente em `out_dir`.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifesto.json"
    if manifest_path.exists() and (model_details is None or run_info is None):
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if model_details is None:
            model_details = {
                m["referencia"]: {k: v for k, v in m.items() if k not in ("referencia", "digest")}
                for m in previous.get("modelos", [])
            }
        if run_info is None:
            run_info = previous.get("execucao")

    rows = build_execution_rows(benchmark)
    digests = {m.get_ollama_reference(): m.exact_version for m in benchmark.slm_models.all()}
    summary, confusion = build_summary(rows, model_details, digests)

    _write_csv(out_dir / "execucoes.csv", EXECUTION_FIELDS, rows)
    _write_csv(out_dir / "resumo.csv", SUMMARY_FIELDS, summary)
    _write_csv(
        out_dir / "confusao.csv",
        ("modelo", "perfil", "rotulo_referencia", "rotulo_previsto", "quantidade"),
        confusion,
    )
    manifest = build_manifest(benchmark, model_details)
    if run_info:
        manifest["execucao"] = run_info
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"rows": rows, "summary": summary, "confusion": confusion, "manifest": manifest}
