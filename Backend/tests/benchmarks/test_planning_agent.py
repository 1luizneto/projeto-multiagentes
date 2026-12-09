"""Agente planejador (Gemini) com LLM falso: prompt, validação, fallback e custo."""

import json
import re
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from benchmarks.classification.planning import (
    AgentPolicy,
    GeminiPlannerClient,
    LLMResponse,
    ModelStats,
    PlanningState,
    ReplayEnvironment,
    parse_decision,
    render_state,
    run_policy,
)
from benchmarks.management.commands.simulate_planning import Command as SimulateCommand

from .test_planning import _rows, _write

ACCURACIES = {"a:1b": 0.85, "b:1b": 0.70, "c:2b": 0.50}
LATENCIES = {"a:1b": 1.0, "b:1b": 0.5, "c:2b": 2.0}
LINE = re.compile(r"- (\S+): (\d+)/(\d+) acertos")


@pytest.fixture
def env():
    return ReplayEnvironment.from_rows(_rows(ACCURACIES, LATENCIES))


def _state(active=("a:1b", "b:1b"), used=40, total=200, round_=2):
    stats = {
        "a:1b": ModelStats("a:1b", n=used, correct=int(used * 0.85), latencies=[1.0]),
        "b:1b": ModelStats("b:1b", n=used, correct=int(used * 0.6), latencies=[0.5]),
    }
    return PlanningState(round=round_, active=list(active), stats=stats, items_used=used, items_total=total)


class GreedyFakeLLM:
    """Lê os acertos de cada modelo no prompt e mantém os que estão a no
    máximo 0,1 do melhor; para quando sobra um."""

    def __init__(self):
        self.prompts = []

    def complete_json(self, prompt):
        self.prompts.append(prompt)
        acc = {m: int(c) / int(n) for m, c, n in LINE.findall(prompt)}
        best = max(acc.values())
        keep = [m for m, a in acc.items() if a >= best - 0.1]
        return LLMResponse(
            text=json.dumps({"manter": keep, "lote": 20, "parar": len(keep) == 1, "justificativa": "mantém os próximos do melhor"}),
            tokens=300,
            seconds=0.8,
        )


class FixedLLM:
    def __init__(self, text=None, error=None):
        self.text, self.error, self.calls = text, error, 0

    def complete_json(self, prompt):
        self.calls += 1
        if self.error:
            raise self.error
        return LLMResponse(text=self.text, tokens=100, seconds=0.5)


# --- prompt ----------------------------------------------------------------


def test_prompt_shows_only_observed_stats():
    prompt = render_state(_state(), min_batch=10)
    assert "a:1b: 34/40 acertos" in prompt
    assert "b:1b: 24/40 acertos" in prompt
    assert "restam 160" in prompt
    # nada da amostra completa nem dos rótulos vaza para o agente
    assert "b2w-" not in prompt and "c:2b" not in prompt


# --- validação da resposta -------------------------------------------------


def test_parse_valid_decision():
    d = parse_decision(json.dumps({"manter": ["a:1b", "b:1b"], "lote": 30, "parar": False, "justificativa": "ok"}), _state(), 10)
    assert d.keep == ["a:1b", "b:1b"] and d.batch_size == 30 and not d.stop
    assert d.reason == "agente: ok"


def test_parse_ignores_unknown_and_dropped_models():
    d = parse_decision(json.dumps({"manter": ["a:1b", "c:2b", "inventado"], "lote": 20}), _state(), 10)
    assert d.keep == ["a:1b"] and d.stop  # c:2b já tinha sido descartado


def test_parse_clamps_batch():
    big = parse_decision(json.dumps({"manter": ["a:1b", "b:1b"], "lote": 9999}), _state(), 10)
    small = parse_decision(json.dumps({"manter": ["a:1b", "b:1b"], "lote": 1}), _state(), 10)
    assert big.batch_size == 160 and small.batch_size == 10


@pytest.mark.parametrize(
    "text",
    ["não é json", "[1, 2]", json.dumps({"lote": 10}), json.dumps({"manter": []}), json.dumps({"manter": ["x"]}),
     json.dumps({"manter": ["a:1b", "b:1b"], "lote": "muitos"})],
)
def test_parse_rejects_unusable_answers(text):
    with pytest.raises((ValueError, json.JSONDecodeError)):
        parse_decision(text, _state(), 10)


# --- política --------------------------------------------------------------


def test_round_zero_does_not_call_llm():
    llm = FixedLLM(text="{}")
    d = AgentPolicy(llm=llm, initial_batch=20).decide(_state(round_=0, used=0))
    assert llm.calls == 0 and d.batch_size == 20 and not d.cost


def test_agent_finds_winner_and_counts_cost(env):
    llm = GreedyFakeLLM()
    r = run_policy(env, AgentPolicy(llm=llm, initial_batch=20), seed=0)
    assert r.correct_choice
    assert r.tests < r.exhaustive_tests
    calls = len(llm.prompts)
    assert calls >= 1
    assert r.policy_cost["chamadas"] == calls
    assert r.policy_cost["tokens"] == 300 * calls
    assert r.policy_cost["seconds"] == pytest.approx(0.8 * calls)
    assert "fallbacks" not in r.policy_cost
    assert any(d["motivo"].startswith("agente:") for d in r.decisions)


@pytest.mark.parametrize("llm", [FixedLLM(error=RuntimeError("API fora do ar")), FixedLLM(text="lixo")])
def test_failures_fall_back_to_racing(env, llm):
    r = run_policy(env, AgentPolicy(llm=llm, initial_batch=20), seed=0)
    assert r.correct_choice  # o racing assume e chega ao fim
    assert r.policy_cost["fallbacks"] == r.policy_cost["chamadas"] == llm.calls >= 1
    assert all("fallback racing" in d["motivo"] for d in r.decisions[1:] if d["motivo"] and "sem LLM" not in d["motivo"])


def test_on_decision_receives_prompt_and_raw_answer(env):
    seen = []
    run_policy(env, AgentPolicy(llm=GreedyFakeLLM(), on_decision=lambda p, raw, d: seen.append((p, raw, d))), seed=0)
    assert seen and "Situação atual" in seen[0][0] and json.loads(seen[0][1])["manter"]


# --- cliente Gemini --------------------------------------------------------


def test_gemini_client_reads_text_and_tokens(settings, monkeypatch):
    settings.GEMINI_API_KEY = "chave-de-teste"
    settings.GEMINI_MODEL = "gemini-teste"
    captured = {}

    def fake_post(client, url, api_key, payload):
        captured.update(url=url, payload=payload)
        return {
            "candidates": [{"content": {"parts": [{"text": '{"manter": ["a"]}'}]}}],
            "usageMetadata": {"totalTokenCount": 421},
        }

    monkeypatch.setattr(
        "benchmarks.services.gemini_judge_client.GeminiJudgeClient._post_with_429_retry", staticmethod(fake_post)
    )
    resp = GeminiPlannerClient().complete_json("prompt")
    assert resp.text == '{"manter": ["a"]}' and resp.tokens == 421 and resp.seconds >= 0
    assert "gemini-teste:generateContent" in captured["url"]
    assert captured["payload"]["generationConfig"]["temperature"] == 0


def test_gemini_client_requires_key(settings):
    settings.GEMINI_API_KEY = None
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        GeminiPlannerClient().complete_json("prompt")


# --- comando ---------------------------------------------------------------


def test_command_with_agent(tmp_path, settings, monkeypatch):
    settings.GEMINI_API_KEY = "chave-de-teste"
    monkeypatch.setattr(SimulateCommand, "make_llm", lambda self: GreedyFakeLLM())
    path = tmp_path / "execucoes.csv"
    _write(path, _rows(ACCURACIES, LATENCIES))
    out = StringIO()
    call_command("simulate_planning", str(path), "--seeds", "3", "--agent", "--agent-seeds", "2", stdout=out)

    assert "agente:" in out.getvalue()
    with open(tmp_path / "simulacao_resumo.csv", encoding="utf-8") as f:
        assert "agente" in f.read()
    log = (tmp_path / "agente_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert log and "prompt" in json.loads(log[0])


def test_command_agent_requires_key(tmp_path, settings):
    settings.GEMINI_API_KEY = None
    path = tmp_path / "execucoes.csv"
    _write(path, _rows(ACCURACIES, LATENCIES))
    with pytest.raises(CommandError, match="GEMINI_API_KEY"):
        call_command("simulate_planning", str(path), "--seeds", "1", "--agent")


def test_gemini_key_goes_in_header_and_never_in_error_messages():
    """A chave não pode aparecer na URL: um erro HTTP (ex.: 503) traz a URL na
    mensagem, e essa mensagem é gravada no agente_log.jsonl."""
    import httpx

    from benchmarks.services.gemini_judge_client import GeminiJudgeClient

    secret = "chave-secreta-de-teste"
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["header"] = request.headers.get("x-goog-api-key")
        return httpx.Response(503, request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(httpx.HTTPStatusError) as excinfo:
            GeminiJudgeClient._post_with_429_retry(
                client, "https://example.test/models/m:generateContent", secret, {}
            )

    assert seen["header"] == secret
    assert secret not in seen["url"]
    assert secret not in str(excinfo.value)
