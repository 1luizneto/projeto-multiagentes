"""Políticas de planejamento: decidem, a cada rodada, quais modelos seguem
sendo testados e com quantos itens novos.

Todas implementam a mesma interface (`decide(state) -> Decision`), então o
script exaustivo, as regras simples e, depois, o agente baseado em LLM são
comparados pelo mesmo runner, sobre os mesmos dados. Uma política nunca vê
resultados que ainda não pediu: o `PlanningState` só traz o que já foi
testado.
"""

import math
import statistics
from dataclasses import dataclass, field
from typing import Protocol

from .environment import Observation

# z de 95% para o intervalo de Wilson.
Z_95 = 1.96


@dataclass
class ModelStats:
    """Resumo das observações já feitas de um modelo."""

    model: str
    n: int = 0
    correct: int = 0
    failures: int = 0
    latencies: list[float] = field(default_factory=list)

    @classmethod
    def from_observations(cls, model: str, observations: list[Observation]) -> "ModelStats":
        stats = cls(model=model)
        for obs in observations:
            stats.n += 1
            stats.correct += int(obs.correct)
            stats.failures += int(not obs.ok)
            # Latência de referência: só inferências warm concluídas (a cold
            # inclui o carregamento do modelo e distorceria a mediana).
            if obs.ok and not obs.cold_start and obs.latency_s is not None:
                stats.latencies.append(obs.latency_s)
        return stats

    @property
    def accuracy(self) -> float | None:
        return self.correct / self.n if self.n else None

    @property
    def median_latency_s(self) -> float | None:
        return statistics.median(self.latencies) if self.latencies else None

    def wilson_interval(self, z: float = Z_95) -> tuple[float, float]:
        """Intervalo de confiança de Wilson para a acurácia. Com n=0, [0, 1]."""
        if self.n == 0:
            return 0.0, 1.0
        p = self.correct / self.n
        denom = 1 + z * z / self.n
        center = (p + z * z / (2 * self.n)) / denom
        half = z * math.sqrt(p * (1 - p) / self.n + z * z / (4 * self.n * self.n)) / denom
        return max(0.0, center - half), min(1.0, center + half)


def rank_models(stats: dict[str, ModelStats], candidates: list[str] | None = None) -> list[str]:
    """Ordena do melhor para o pior: maior acurácia; empate → menor latência
    mediana warm; empate → nome. É o mesmo critério de escolha final para
    todas as estratégias, para que a comparação entre elas seja justa."""
    names = candidates if candidates is not None else list(stats)

    def key(name: str):
        s = stats[name]
        acc = s.accuracy if s.accuracy is not None else -1.0
        lat = s.median_latency_s if s.median_latency_s is not None else math.inf
        return (-acc, lat, name)

    return sorted(names, key=key)


@dataclass
class PlanningState:
    round: int
    active: list[str]
    stats: dict[str, ModelStats]
    items_used: int
    items_total: int

    @property
    def items_remaining(self) -> int:
        return self.items_total - self.items_used


@dataclass
class Decision:
    """O que testar a seguir.

    `keep`: modelos que continuam (os demais são descartados de vez).
    `batch_size`: quantos itens novos cada modelo mantido responde.
    `stop`: encerra; a escolha final sai do `rank_models` dos modelos ativos.
    `cost`: custo da própria decisão (ex.: tokens e segundos de um agente
    LLM); regras simples não têm custo.
    """

    keep: list[str]
    batch_size: int = 0
    stop: bool = False
    reason: str = ""
    cost: dict[str, float] = field(default_factory=dict)


class Policy(Protocol):
    name: str

    def decide(self, state: PlanningState) -> Decision: ...


class ExhaustivePolicy:
    """Baseline do script: testa todos os modelos em todos os itens."""

    name = "exaustivo"

    def decide(self, state: PlanningState) -> Decision:
        if state.round == 0:
            return Decision(keep=list(state.active), batch_size=state.items_total, reason="testa tudo")
        return Decision(keep=list(state.active), stop=True, reason="todos os itens testados")


class SuccessiveHalvingPolicy:
    """Regra simples: a cada rodada, mantém a melhor metade (arredondada para
    cima) e dobra o número de itens. Para quando sobra um modelo."""

    name = "halving"

    def __init__(self, initial_batch: int = 20):
        if initial_batch < 1:
            raise ValueError("initial_batch deve ser >= 1.")
        self.initial_batch = initial_batch

    def decide(self, state: PlanningState) -> Decision:
        if state.round == 0:
            return Decision(
                keep=list(state.active), batch_size=self.initial_batch,
                reason=f"rodada inicial com {self.initial_batch} itens",
            )
        ranked = rank_models(state.stats, state.active)
        keep = ranked[: math.ceil(len(ranked) / 2)]
        if len(keep) == 1:
            return Decision(keep=keep, stop=True, reason=f"sobrou {keep[0]}")
        batch = self.initial_batch * 2 ** state.round
        dropped = [m for m in ranked if m not in keep]
        return Decision(
            keep=keep, batch_size=batch,
            reason=f"descarta {', '.join(dropped)}; próxima rodada com {batch} itens",
        )


class RacingPolicy:
    """Regra simples com intervalo de confiança ("racing"): testa em lotes
    fixos e descarta um modelo quando o limite superior de Wilson da acurácia
    dele fica abaixo do limite inferior do melhor. Só elimina depois de
    `min_items` itens, para não decidir com amostra minúscula."""

    name = "racing"

    def __init__(self, batch: int = 20, min_items: int = 40, z: float = Z_95):
        if batch < 1 or min_items < 0:
            raise ValueError("batch deve ser >= 1 e min_items >= 0.")
        self.batch = batch
        self.min_items = min_items
        self.z = z

    def decide(self, state: PlanningState) -> Decision:
        if state.round == 0 or state.items_used < self.min_items:
            return Decision(keep=list(state.active), batch_size=self.batch, reason="coletando amostra mínima")

        intervals = {m: state.stats[m].wilson_interval(self.z) for m in state.active}
        best_lower = max(low for low, _ in intervals.values())
        keep = [m for m in state.active if intervals[m][1] >= best_lower]
        if not keep:  # só por segurança numérica
            keep = rank_models(state.stats, state.active)[:1]
        dropped = [m for m in state.active if m not in keep]
        if len(keep) == 1:
            return Decision(keep=keep, stop=True, reason=f"{keep[0]} é melhor com 95% de confiança")
        reason = f"descarta {', '.join(dropped)}" if dropped else "nenhum modelo separado ainda"
        return Decision(keep=keep, batch_size=self.batch, reason=reason)


POLICIES = {
    ExhaustivePolicy.name: ExhaustivePolicy,
    SuccessiveHalvingPolicy.name: SuccessiveHalvingPolicy,
    RacingPolicy.name: RacingPolicy,
}
