"""Agente planejador baseado em LLM (Gemini).

É mais uma política de planejamento: recebe o mesmo estado que as regras
simples (só o que já foi testado) e devolve a mesma `Decision`. A diferença
é que a decisão vem de um LLM, que lê as estatísticas de cada modelo e
justifica em texto o que fazer.

Controles (validação e segurança da decisão):
- a resposta precisa ser JSON no formato pedido; nomes de modelo
  desconhecidos são ignorados;
- nunca descarta todos os modelos e nunca "ressuscita" um já descartado;
- o tamanho do lote fica em [min_batch, itens restantes];
- se a chamada falhar ou a resposta for inválida, a rodada usa a decisão do
  `RacingPolicy` (fallback) e isso é contado no custo;
- a rodada 0 não chama o LLM (sem dados, não há o que decidir).

Custo contabilizado em `Decision.cost`: tokens, segundos, chamadas e
fallbacks. O runner soma por execução.
"""

import json
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from .policies import Decision, PlanningState, RacingPolicy

AGENT_PROMPT_TEMPLATE = """\
Você é o agente planejador de um benchmark de modelos de linguagem pequenos \
(SLMs) numa tarefa de classificação de sentimento (positivo/neutro/negativo).
Objetivo: descobrir o modelo de MAIOR ACURÁCIA gastando o MENOR número de \
testes possível. Em empate de acurácia, o melhor é o de menor latência.
Descartar o melhor modelo é um erro grave; gastar testes a mais é um custo.

Situação atual (rodada {round}):
- itens já usados por modelo ativo: {items_used} de {items_total} \
(restam {items_remaining})
- modelos ativos (os não listados já foram descartados):
{models_table}

O intervalo é o de Wilson com 95% de confiança para a acurácia. Falhas e \
timeouts contam como erro.

Decida a próxima rodada e responda SOMENTE com um objeto JSON:
{{
  "manter": [nomes exatos dos modelos que continuam; pelo menos um],
  "lote": número de itens novos que cada modelo mantido vai responder \
(entre {min_batch} e {items_remaining}),
  "parar": true para encerrar agora e escolher o melhor entre os mantidos,
  "justificativa": "uma frase explicando a decisão"
}}
"""


@dataclass
class LLMResponse:
    text: str
    tokens: int = 0
    seconds: float = 0.0


class LLMClient(Protocol):
    def complete_json(self, prompt: str) -> LLMResponse: ...


class GeminiPlannerClient:
    """Chamada `generateContent` com saída JSON. Reaproveita o retry de 429
    do juiz (US-22). Lê GEMINI_API_KEY e GEMINI_MODEL das settings."""

    def __init__(self, model: str | None = None, timeout: float = 60.0):
        self.model = model
        self.timeout = timeout

    def complete_json(self, prompt: str) -> LLMResponse:
        import httpx
        from django.conf import settings

        from benchmarks.services.gemini_judge_client import GEMINI_BASE_URL, GeminiJudgeClient

        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise RuntimeError("Agente indisponível: GEMINI_API_KEY não configurada.")
        model = self.model or settings.GEMINI_MODEL
        url = f"{GEMINI_BASE_URL}/models/{model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
        }
        started = time.perf_counter()
        with httpx.Client(timeout=self.timeout) as client:
            body = GeminiJudgeClient._post_with_429_retry(client, url, api_key, payload)
        elapsed = time.perf_counter() - started
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        tokens = int((body.get("usageMetadata") or {}).get("totalTokenCount") or 0)
        return LLMResponse(text=text, tokens=tokens, seconds=elapsed)


def _fmt(value: float | None, spec: str) -> str:
    return format(value, spec) if value is not None else "-"


def render_state(state: PlanningState, min_batch: int) -> str:
    lines = []
    for name in state.active:
        s = state.stats[name]
        low, high = s.wilson_interval()
        lines.append(
            f"  - {name}: {s.correct}/{s.n} acertos (acurácia {_fmt(s.accuracy, '.3f')},"
            f" intervalo [{low:.3f}, {high:.3f}]), latência mediana {_fmt(s.median_latency_s, '.2f')} s,"
            f" falhas {s.failures}"
        )
    return AGENT_PROMPT_TEMPLATE.format(
        round=state.round,
        items_used=state.items_used,
        items_total=state.items_total,
        items_remaining=state.items_remaining,
        models_table="\n".join(lines),
        min_batch=min_batch,
    )


def parse_decision(text: str, state: PlanningState, min_batch: int) -> Decision:
    """Valida a resposta do LLM e a converte em `Decision`. Levanta
    ValueError se não houver decisão utilizável."""
    data: Any = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("a resposta não é um objeto JSON")
    keep_raw = data.get("manter")
    if not isinstance(keep_raw, list):
        raise ValueError("campo 'manter' ausente ou não é lista")
    keep = [m for m in state.active if m in {str(x) for x in keep_raw}]
    if not keep:
        raise ValueError("nenhum modelo ativo válido em 'manter'")
    stop = bool(data.get("parar", False)) or len(keep) == 1
    try:
        batch = int(data.get("lote") or 0)
    except (TypeError, ValueError) as e:
        raise ValueError("campo 'lote' não é número") from e
    remaining = state.items_remaining
    batch = 0 if stop else max(min(batch, remaining), min(min_batch, remaining))
    reason = str(data.get("justificativa") or "").strip()[:300]
    return Decision(keep=keep, batch_size=batch, stop=stop, reason=f"agente: {reason}")


class AgentPolicy:
    """Política cujas decisões vêm de um LLM, com fallback para racing."""

    name = "agente"

    def __init__(
        self,
        llm: LLMClient | None = None,
        initial_batch: int = 20,
        min_batch: int = 10,
        fallback: RacingPolicy | None = None,
        on_decision: Callable[[str, str, Decision], None] | None = None,
    ):
        self.llm = llm or GeminiPlannerClient()
        self.initial_batch = initial_batch
        self.min_batch = min_batch
        self.fallback = fallback or RacingPolicy(batch=initial_batch, min_items=0)
        self.on_decision = on_decision

    def decide(self, state: PlanningState) -> Decision:
        if state.round == 0:
            return Decision(
                keep=list(state.active), batch_size=self.initial_batch,
                reason=f"rodada inicial com {self.initial_batch} itens (sem LLM)",
            )
        if len(state.active) == 1 or state.items_remaining == 0:
            return Decision(keep=list(state.active), stop=True, reason="nada mais a decidir (sem LLM)")

        prompt = render_state(state, self.min_batch)
        cost: dict[str, float] = {"chamadas": 1}
        try:
            response = self.llm.complete_json(prompt)
            cost["tokens"] = response.tokens
            cost["seconds"] = response.seconds
            decision = parse_decision(response.text, state, self.min_batch)
            raw = response.text
        except Exception as e:  # noqa: BLE001 — qualquer falha vira fallback
            decision = self.fallback.decide(state)
            decision.reason = f"fallback racing ({type(e).__name__}: {e}); {decision.reason}"[:300]
            cost["fallbacks"] = 1
            raw = ""
        decision.cost = cost
        if self.on_decision:
            self.on_decision(prompt, raw, decision)
        return decision
