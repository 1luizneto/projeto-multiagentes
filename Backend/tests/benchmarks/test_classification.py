"""Sprint 03 — tarefa de classificação de sentimento (B2W)."""

import csv
import json
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from benchmarks.classification import (
    DEFAULT_SAMPLE_PATH,
    LABELS,
    build_balanced_sample,
    classification_metrics,
    file_sha256,
    normalize_prediction,
    rating_to_label,
    read_sample,
    render_prompt,
    select_balanced_subset,
    write_sample,
)
from benchmarks.classification.experiment import (
    GENERATION_SETTINGS,
    create_classification_benchmark,
    is_classification_benchmark,
)
from benchmarks.classification.report import build_summary, write_report
from benchmarks.models import (
    BenchmarkConfig,
    Execution,
    ExecutionStatus,
    GenerationParameters,
    ModelType,
    SlmModel,
    TextPrompt,
)
from hardware_profiles.models import HardwareProfile
from ollama_metrics.models import OllamaMetric, ResourceUsageSample

SAMPLE_SHA256 = "bd59f537367bd4c9d9b32f3ff8c5b995ccb31a81ed183bff842c23771622c2b5"


# --------------------------------------------------------------------------
# Rótulos e normalização
# --------------------------------------------------------------------------
class TestRatingToLabel:
    @pytest.mark.parametrize(
        "rating, label",
        [(1, "negativo"), (2, "negativo"), (3, "neutro"), (4, "positivo"), (5, "positivo")],
    )
    def test_mapeamento(self, rating, label):
        assert rating_to_label(rating) == label

    @pytest.mark.parametrize("rating", [0, 6, -1])
    def test_fora_do_intervalo(self, rating):
        with pytest.raises(ValueError):
            rating_to_label(rating)


class TestNormalizePrediction:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            ("positivo", "positivo"),
            ("Positivo.", "positivo"),
            ("  NEGATIVO\n", "negativo"),
            ("**Neutro**", "neutro"),
            ("Sentimento: negativa", "negativo"),
            ("Positive", "positivo"),
            ("neutral", "neutro"),
            ("A avaliação é negativa.", "negativo"),
            ("<think>talvez positivo</think> Negativo", "negativo"),
        ],
    )
    def test_respostas_validas(self, raw, expected):
        assert normalize_prediction(raw) == expected

    @pytest.mark.parametrize(
        "raw",
        [None, "", "   ", "Não sei", "positivo ou neutro", "Bom produto", "misto"],
    )
    def test_respostas_invalidas_ou_ambiguas(self, raw):
        assert normalize_prediction(raw) is None


# --------------------------------------------------------------------------
# Métricas
# --------------------------------------------------------------------------
class TestClassificationMetrics:
    def test_exemplo_calculado_a_mao(self):
        y_true = ["positivo", "positivo", "neutro", "neutro", "negativo", "negativo"]
        y_pred = ["positivo", "neutro", "neutro", None, "negativo", "positivo"]
        m = classification_metrics(y_true, y_pred)

        assert m["n"] == 6
        assert m["correct"] == 3
        assert m["accuracy"] == pytest.approx(0.5)
        assert m["invalid"] == 1
        assert m["invalid_rate"] == pytest.approx(1 / 6)
        # positivo: tp=1 fp=1 fn=1 → P=0.5 R=0.5 F1=0.5
        assert m["per_class"]["positivo"]["f1"] == pytest.approx(0.5)
        # neutro: tp=1 fp=1 fn=1 (o inválido é FN) → F1=0.5
        assert m["per_class"]["neutro"]["f1"] == pytest.approx(0.5)
        # negativo: tp=1 fp=0 fn=1 → P=1 R=0.5 F1=2/3
        assert m["per_class"]["negativo"]["precision"] == pytest.approx(1.0)
        assert m["per_class"]["negativo"]["f1"] == pytest.approx(2 / 3)
        assert m["macro_f1"] == pytest.approx((0.5 + 0.5 + 2 / 3) / 3)
        assert m["confusion"]["neutro"]["invalido"] == 1
        assert m["confusion"]["negativo"]["positivo"] == 1

    def test_tudo_certo(self):
        m = classification_metrics(list(LABELS), list(LABELS))
        assert m["accuracy"] == 1.0
        assert m["macro_f1"] == 1.0

    def test_vazio(self):
        m = classification_metrics([], [])
        assert m["accuracy"] is None and m["macro_f1"] is None

    def test_tamanhos_diferentes(self):
        with pytest.raises(ValueError):
            classification_metrics(["positivo"], [])


# --------------------------------------------------------------------------
# Dataset
# --------------------------------------------------------------------------
def _write_fake_b2w(path, rows):
    fields = ["submission_date", "overall_rating", "review_text", "review_title"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for rating, text in rows:
            writer.writerow({"submission_date": "2018-01-01", "overall_rating": rating, "review_text": text, "review_title": "t"})


@pytest.fixture
def fake_b2w(tmp_path):
    rows = []
    for rating in (1, 2, 3, 4, 5):
        for i in range(10):
            rows.append((rating, f"Avaliação número {i} com nota {rating} e texto suficiente."))
    rows.append((5, "curto"))  # descartado por tamanho
    rows.append((1, "x" * 700))  # descartado por tamanho
    rows.append((5, "Avaliação número 0 com nota 5 e texto suficiente."))  # duplicado
    rows.append(("", "Sem nota nenhuma mas com texto suficiente aqui."))  # sem nota
    path = tmp_path / "b2w.csv"
    _write_fake_b2w(path, rows)
    return path


class TestDataset:
    def test_amostra_balanceada_e_filtrada(self, fake_b2w):
        items = build_balanced_sample(fake_b2w, per_class=5, seed=1)
        assert len(items) == 15
        assert {label: sum(i.label == label for i in items) for label in LABELS} == {
            "positivo": 5, "neutro": 5, "negativo": 5,
        }
        assert all(20 <= len(i.text) <= 600 for i in items)
        assert len({i.text for i in items}) == 15
        assert [i.id for i in items][:2] == ["b2w-0001", "b2w-0002"]

    def test_deterministico(self, fake_b2w, tmp_path):
        a = tmp_path / "a.csv"
        b = tmp_path / "b.csv"
        write_sample(build_balanced_sample(fake_b2w, per_class=5, seed=7), a)
        write_sample(build_balanced_sample(fake_b2w, per_class=5, seed=7), b)
        assert a.read_bytes() == b.read_bytes()
        assert read_sample(a) == build_balanced_sample(fake_b2w, per_class=5, seed=7)

    def test_classe_sem_itens_suficientes(self, fake_b2w):
        with pytest.raises(ValueError):
            build_balanced_sample(fake_b2w, per_class=11)  # neutro só tem 10

    def test_amostra_versionada(self):
        items = read_sample(DEFAULT_SAMPLE_PATH)
        assert len(items) == 300
        assert {label: sum(i.label == label for i in items) for label in LABELS} == {
            "positivo": 100, "neutro": 100, "negativo": 100,
        }
        assert all(rating_to_label(i.rating) == i.label for i in items)
        assert file_sha256(DEFAULT_SAMPLE_PATH) == SAMPLE_SHA256

    def test_subconjunto_balanceado(self):
        items = read_sample(DEFAULT_SAMPLE_PATH)
        subset = select_balanced_subset(items, 31)
        counts = {label: sum(i.label == label for i in subset) for label in LABELS}
        assert len(subset) == 31
        assert sorted(counts.values()) == [10, 10, 11]
        # preserva a ordem original do arquivo
        positions = [items.index(i) for i in subset]
        assert positions == sorted(positions)
        assert select_balanced_subset(items, None) == items

    def test_render_prompt(self):
        prompt = render_prompt("Chegou   quebrado.\nPéssimo")
        assert "Avaliação: Chegou quebrado. Péssimo" in prompt
        assert "positivo, neutro ou negativo" in prompt
        assert prompt.endswith("Sentimento:")


# --------------------------------------------------------------------------
# Montagem do benchmark
# --------------------------------------------------------------------------
def _model(name, tag, digest):
    return SlmModel.objects.create(
        name=name, tag=tag, exact_version=digest, family="f", size="1B",
        model_type=ModelType.TEXT, is_downloaded=True,
    )


@pytest.fixture
def modelos_e_perfil(db):
    _model("llama3.2", "1b", "sha256:aaa")
    _model("qwen2.5", "1.5b", "sha256:bbb")
    HardwareProfile.objects.create(name="2cpu-4gb", vcpus=2, ram_mb=4096)


class TestCreateBenchmark:
    def test_cria_benchmark_com_config_fixa(self, modelos_e_perfil):
        bench = create_classification_benchmark(
            "classif-teste", model_refs=["llama3.2:1b", "qwen2.5:1.5b"], limit=30, ensure_models=None,
        )
        assert bench.prompts.count() == 30
        assert bench.slm_models.count() == 2
        assert bench.hardware_profiles.get().name == "2cpu-4gb"
        assert bench.number_of_executions == 1
        assert bench.generation_parameters.get_ollama_payload() == {
            k: GENERATION_SETTINGS[k]
            for k in ("temperature", "seed", "num_ctx", "num_predict", "top_k", "top_p", "repeat_penalty")
        }
        assert set(bench.prompts.values_list("expected_response", flat=True)) == set(LABELS)
        assert is_classification_benchmark(bench)

    def test_modelo_ausente_sem_provisionamento(self, modelos_e_perfil):
        with pytest.raises(ValueError, match="gemma2:2b"):
            create_classification_benchmark("x", model_refs=["gemma2:2b"], ensure_models=None)

    def test_provisiona_modelo_ausente(self, modelos_e_perfil):
        chamados = []

        def fake_provision(refs):
            chamados.extend(refs)
            _model("gemma2", "2b", "sha256:ccc")

        bench = create_classification_benchmark(
            "x", model_refs=["gemma2:2b"], limit=3, ensure_models=fake_provision,
        )
        assert chamados == ["gemma2:2b"]
        assert bench.slm_models.get().name == "gemma2"

    def test_perfil_inexistente(self, modelos_e_perfil):
        with pytest.raises(ValueError, match="Perfil"):
            create_classification_benchmark(
                "x", model_refs=["llama3.2:1b"], profile_name="nao-existe", ensure_models=None,
            )

    def test_nome_duplicado(self, modelos_e_perfil):
        create_classification_benchmark("x", model_refs=["llama3.2:1b"], limit=3, ensure_models=None)
        with pytest.raises(ValueError, match="Já existe"):
            create_classification_benchmark("x", model_refs=["llama3.2:1b"], limit=3, ensure_models=None)

    def test_benchmark_comum_nao_e_de_classificacao(self, db):
        params = GenerationParameters.objects.create()
        bench = BenchmarkConfig.objects.create(name="comum", generation_parameters=params)
        TextPrompt.objects.create(benchmark_config=bench, label="q1", text="Capital?", expected_response="Brasília")
        assert not is_classification_benchmark(bench)


# --------------------------------------------------------------------------
# Relatório
# --------------------------------------------------------------------------
@pytest.fixture
def rodada(modelos_e_perfil):
    """Benchmark com 6 itens e 2 modelos, com execuções já 'rodadas'."""
    bench = create_classification_benchmark(
        "classif-relatorio", model_refs=["llama3.2:1b", "qwen2.5:1.5b"], limit=6, ensure_models=None,
    )
    profile = bench.hardware_profiles.get()
    prompts = list(bench.prompts.order_by("label"))
    llama = SlmModel.objects.get(name="llama3.2")
    qwen = SlmModel.objects.get(name="qwen2.5")

    def run(model, responses):
        for i, (prompt, resp) in enumerate(zip(prompts, responses)):
            if resp == "TIMEOUT":
                Execution.objects.create(
                    benchmark=bench, model=model, hardware_profile=profile, prompt=prompt,
                    attempt_number=1, status=ExecutionStatus.TIMEOUT, error="Timeout",
                )
                continue
            e = Execution.objects.create(
                benchmark=bench, model=model, hardware_profile=profile, prompt=prompt,
                attempt_number=1, status=ExecutionStatus.COMPLETED, generated_response=resp,
                response_time=5.0 if i == 0 else 1.0 + i / 10, is_cold_start=(i == 0),
            )
            OllamaMetric.objects.create(
                execution_id=str(e.id), model_name=str(model), repetition_number=1,
                total_duration_ns=1_000_000_000, load_duration_ns=4_000_000_000 if i == 0 else 1_000_000,
                prompt_eval_count=80, eval_count=2, tokens_per_second=20.0 + i,
            )
            ResourceUsageSample.objects.create(
                execution_id=str(e.id), model_name=str(model), repetition_number=1,
                peak_ram_mb=900.0 + i, avg_cpu_percent=150.0,
            )

    # llama acerta tudo
    run(llama, [p.expected_response.capitalize() + "." for p in prompts])
    # qwen: 1 errado, 1 inválido, 1 timeout, 3 certos
    wrong = {"positivo": "negativo", "neutro": "positivo", "negativo": "neutro"}
    qwen_resp = [p.expected_response for p in prompts]
    qwen_resp[1] = wrong[prompts[1].expected_response]
    qwen_resp[2] = "Não consigo avaliar"
    qwen_resp[3] = "TIMEOUT"
    run(qwen, qwen_resp)
    return bench


class TestReport:
    def test_gera_arquivos_e_resumo(self, rodada, tmp_path):
        details = {"llama3.2:1b": {"quantization_level": "Q8_0", "parameter_size": "1.2B"}}
        report = write_report(rodada, tmp_path, model_details=details, run_info={"duracao_total_s": 12.5})

        for name in ("execucoes.csv", "resumo.csv", "confusao.csv", "manifesto.json"):
            assert (tmp_path / name).exists()

        summary = {s["modelo"]: s for s in report["summary"]}
        llama, qwen = summary["llama3.2:1b"], summary["qwen2.5:1.5b"]
        assert report["summary"][0]["modelo"] == "llama3.2:1b"  # ordenado por F1

        assert llama["acuracia"] == 1.0 and llama["f1_macro"] == 1.0
        assert llama["quantizacao"] == "Q8_0" and llama["digest"] == "sha256:aaa"
        assert llama["n_cold"] == 1 and llama["n_warm"] == 5
        assert llama["latencia_cold_media_s"] == 5.0
        assert llama["carregamento_cold_medio_ms"] == 4000.0
        assert llama["latencia_warm_mediana_s"] == pytest.approx(1.3)
        assert llama["pico_ram_mb_max"] == 905.0

        assert qwen["itens"] == 6 and qwen["concluidas"] == 5 and qwen["timeouts"] == 1
        assert qwen["respostas_invalidas"] == 1
        assert qwen["acuracia"] == pytest.approx(3 / 5)
        assert qwen["acuracia_sobre_total"] == pytest.approx(3 / 6)

        with open(tmp_path / "execucoes.csv", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 12
        timeout_row = next(r for r in rows if r["status"] == "TIMEOUT")
        assert timeout_row["rotulo_previsto"] == "" and timeout_row["acertou"] == ""
        assert any(r["rotulo_previsto"] == "invalido" for r in rows)

        manifest = json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))
        assert manifest["dataset"]["sha256"] == SAMPLE_SHA256
        assert manifest["parametros_geracao"]["temperature"] == 0.0
        assert manifest["execucao"]["duracao_total_s"] == 12.5
        assert manifest["prompt"]["exemplo_renderizado"].endswith("Sentimento:")

    def test_reexportar_reaproveita_manifesto(self, rodada, tmp_path):
        details = {"llama3.2:1b": {"quantization_level": "Q8_0"}}
        write_report(rodada, tmp_path, model_details=details, run_info={"duracao_total_s": 1.0})
        report = write_report(rodada, tmp_path)
        llama = next(s for s in report["summary"] if s["modelo"] == "llama3.2:1b")
        assert llama["quantizacao"] == "Q8_0"
        assert report["manifest"]["execucao"]["duracao_total_s"] == 1.0

    def test_confusao_inclui_invalidos(self, rodada, tmp_path):
        report = write_report(rodada, tmp_path)
        qwen_invalid = [
            c for c in report["confusion"]
            if c["modelo"] == "qwen2.5:1.5b" and c["rotulo_previsto"] == "invalido"
        ]
        assert sum(c["quantidade"] for c in qwen_invalid) == 1

    def test_resumo_sem_execucoes_concluidas(self):
        rows = [{
            "modelo": "m:1", "perfil": "p", "status": ExecutionStatus.FAILED,
            "rotulo_referencia": "positivo", "rotulo_previsto": "", "cold_start": "",
            "latencia_s": None, "tokens_por_s": None, "load_duration_ms": None,
            "pico_ram_mb": None, "cpu_medio_pct": None,
        }]
        summary, _ = build_summary(rows)
        assert summary[0]["acuracia"] is None
        assert summary[0]["falhas"] == 1
        assert summary[0]["acuracia_sobre_total"] == 0.0


# --------------------------------------------------------------------------
# Comandos
# --------------------------------------------------------------------------
class TestCommands:
    def test_setup_e_export(self, modelos_e_perfil, tmp_path):
        out = StringIO()
        call_command(
            "setup_classification_benchmark", "--name", "cmd", "--models", "llama3.2:1b",
            "--limit", "9", "--no-pull", "--num-predict", "5", stdout=out,
        )
        bench = BenchmarkConfig.objects.get(name="cmd")
        assert bench.prompts.count() == 9
        assert bench.generation_parameters.num_predict == 5
        assert "execuções previstas: 9" in out.getvalue()

        call_command("export_classification_report", "--name", "cmd", "--out", str(tmp_path), stdout=StringIO())
        assert (tmp_path / "resumo.csv").exists()

    def test_setup_modelo_ausente(self, modelos_e_perfil):
        with pytest.raises(CommandError):
            call_command(
                "setup_classification_benchmark", "--name", "cmd", "--models", "gemma2:2b",
                "--no-pull", stdout=StringIO(),
            )

    def test_run_recusa_benchmark_comum(self, db):
        params = GenerationParameters.objects.create()
        bench = BenchmarkConfig.objects.create(name="comum", generation_parameters=params)
        TextPrompt.objects.create(benchmark_config=bench, label="q1", text="Capital?", expected_response="Brasília")
        with pytest.raises(CommandError):
            call_command("run_classification_benchmark", "--name", "comum", stdout=StringIO())

    def test_run_gera_relatorio_com_executor_mockado(self, rodada, tmp_path, mocker):
        mocker.patch(
            "benchmarks.management.commands.run_classification_benchmark.BenchmarkExecutor.execute_all",
            return_value={"status": "COMPLETED"},
        )
        mocker.patch(
            "benchmarks.management.commands.run_classification_benchmark.capture_model_details",
            return_value={"llama3.2:1b": {"quantization_level": "Q8_0"}},
        )
        out = StringIO()
        call_command("run_classification_benchmark", "--name", rodada.name, "--out", str(tmp_path), stdout=out)
        assert "llama3.2:1b" in out.getvalue()
        manifest = json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))
        assert manifest["execucao"]["progresso"] == {"status": "COMPLETED"}
        llama = next(m for m in manifest["modelos"] if m["referencia"] == "llama3.2:1b")
        assert llama["quantization_level"] == "Q8_0"
        assert llama["digest"] == "sha256:aaa"


# --- download de modelos com retry -----------------------------------------


class _FlakyPull:
    """Falha nas `failures` primeiras chamadas de pull_model, depois conclui."""

    def __init__(self, failures):
        self.failures = failures
        self.calls = 0

    def pull_model(self, ref):
        self.calls += 1
        if self.calls <= self.failures:
            yield {"status": "pulling"}
            raise RuntimeError("EOF (status code: -1)")
        yield {"status": "success"}


def test_pull_with_retry_recovers_from_dropped_connection():
    from benchmarks.classification.experiment import pull_with_retry

    svc, waits = _FlakyPull(failures=2), []
    pull_with_retry(svc, "qwen2.5:1.5b", attempts=5, backoff_seconds=1, sleep=waits.append)
    assert svc.calls == 3
    assert waits == [1, 2]


def test_pull_with_retry_gives_up_after_attempts():
    from benchmarks.classification.experiment import pull_with_retry

    svc = _FlakyPull(failures=10)
    with pytest.raises(RuntimeError, match="EOF"):
        pull_with_retry(svc, "gemma2:2b", attempts=3, backoff_seconds=0, sleep=lambda s: None)
    assert svc.calls == 3


def test_default_models_share_the_same_quantization():
    from benchmarks.classification.experiment import DEFAULT_MODELS, DEFAULT_QUANTIZATION, split_model_ref

    assert len(DEFAULT_MODELS) == 3
    for ref in DEFAULT_MODELS:
        _, tag = split_model_ref(ref)
        assert tag.endswith(f"-{DEFAULT_QUANTIZATION}"), ref
