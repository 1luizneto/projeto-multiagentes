"""Executa uma política contra um ambiente e mede o resultado.

Para cada estratégia mede: quantos testes (inferências) pediu, quanto tempo
de inferência isso custaria, quanto a própria decisão custou (agente LLM) e
se escolheu o mesmo modelo que a avaliação exaustiva escolheria. A "verdade"
é o ranking com todos os itens da rodada gravada.
"""

import random
import statistics
from dataclasses import dataclass, field
from typing import Iterable

from .environment import Observation, ReplayEnvironment
from .policies import Decision, ModelStats, PlanningState, Policy, rank_models

MAX_ROUNDS = 1000


@dataclass
class PlanningResult:
    policy: str
    seed: int
    chosen: str
    best: str
    tests: int
    exhaustive_tests: int
    inference_time_s: float
    failures: int
    rounds: int
    chosen_accuracy_full: float
    best_accuracy_full: float
    decisions: list[dict] = field(default_factory=list)
    policy_cost: dict[str, float] = field(default_factory=dict)

    @property
    def correct_choice(self) -> bool:
        return self.chosen == self.best

    @property
    def regret(self) -> float:
        """Perda de acurácia (na amostra completa) por não ter escolhido o melhor."""
        return self.best_accuracy_full - self.chosen_accuracy_full

    @property
    def tests_saved_pct(self) -> float:
        return 100.0 * (1 - self.tests / self.exhaustive_tests) if self.exhaustive_tests else 0.0

    def as_row(self) -> dict:
        return {
            "estrategia": self.policy,
            "semente": self.seed,
            "escolhido": self.chosen,
            "melhor_exaustivo": self.best,
            "escolha_correta": self.correct_choice,
            "acuracia_escolhido": round(self.chosen_accuracy_full, 4),
            "acuracia_melhor": round(self.best_accuracy_full, 4),
            "perda_acuracia": round(self.regret, 4),
            "testes": self.tests,
            "testes_exaustivo": self.exhaustive_tests,
            "economia_testes_pct": round(self.tests_saved_pct, 1),
            "tempo_inferencia_s": round(self.inference_time_s, 1),
            "falhas": self.failures,
            "rodadas": self.rounds,
            "custo_tokens_agente": self.policy_cost.get("tokens", 0),
            "custo_segundos_agente": round(self.policy_cost.get("seconds", 0.0), 2),
            "chamadas_agente": self.policy_cost.get("chamadas", 0),
            "fallbacks_agente": self.policy_cost.get("fallbacks", 0),
        }


def ground_truth(env: ReplayEnvironment) -> dict[str, ModelStats]:
    return {m: ModelStats.from_observations(m, env.all_observations(m)) for m in env.models()}


def run_policy(env: ReplayEnvironment, policy: Policy, seed: int = 0) -> PlanningResult:
    """Roda uma política até ela parar ou os itens acabarem.

    A ordem dos itens é sorteada pela semente e é a mesma para todos os
    modelos (cada rodada usa itens novos, os mesmos para quem continua).
    """
    order = env.items()
    random.Random(seed).shuffle(order)
    models = env.models()

    observations: dict[str, list[Observation]] = {m: [] for m in models}
    active = list(models)
    used = 0
    decisions: list[dict] = []
    cost: dict[str, float] = {}

    for round_ in range(MAX_ROUNDS):
        stats = {m: ModelStats.from_observations(m, observations[m]) for m in models}
        state = PlanningState(round=round_, active=list(active), stats=stats, items_used=used, items_total=len(order))
        decision: Decision = policy.decide(state)
        for k, v in decision.cost.items():
            cost[k] = cost.get(k, 0) + v

        keep = [m for m in decision.keep if m in active]
        if not keep:
            raise ValueError(f"A política {policy.name} descartou todos os modelos na rodada {round_}.")
        active = keep
        batch = order[used: used + max(decision.batch_size, 0)]
        decisions.append(
            {"rodada": round_, "ativos": list(active), "lote": len(batch), "parar": decision.stop, "motivo": decision.reason}
        )
        if decision.stop or not batch:
            break
        for model in active:
            observations[model].extend(env.run(model, item) for item in batch)
        used += len(batch)
    else:
        raise RuntimeError(f"A política {policy.name} não parou em {MAX_ROUNDS} rodadas.")

    final_stats = {m: ModelStats.from_observations(m, observations[m]) for m in models}
    chosen = rank_models(final_stats, active)[0]
    truth = ground_truth(env)
    best = rank_models(truth)[0]
    all_obs = [o for obs in observations.values() for o in obs]

    return PlanningResult(
        policy=policy.name,
        seed=seed,
        chosen=chosen,
        best=best,
        tests=len(all_obs),
        exhaustive_tests=len(models) * len(order),
        inference_time_s=sum(o.latency_s or 0.0 for o in all_obs),
        failures=sum(1 for o in all_obs if not o.ok),
        rounds=len(decisions),
        chosen_accuracy_full=truth[chosen].accuracy or 0.0,
        best_accuracy_full=truth[best].accuracy or 0.0,
        decisions=decisions,
        policy_cost=cost,
    )


def simulate(env: ReplayEnvironment, policies: Iterable[Policy], seeds: Iterable[int]) -> list[PlanningResult]:
    seeds = list(seeds)
    return [run_policy(env, policy, seed) for policy in policies for seed in seeds]


def summarize(results: list[PlanningResult]) -> list[dict]:
    """Uma linha por estratégia, com médias sobre as sementes."""
    by_policy: dict[str, list[PlanningResult]] = {}
    for r in results:
        by_policy.setdefault(r.policy, []).append(r)

    rows = []
    for name, rs in by_policy.items():
        rows.append(
            {
                "estrategia": name,
                "execucoes": len(rs),
                "taxa_escolha_correta": round(sum(r.correct_choice for r in rs) / len(rs), 3),
                "perda_acuracia_media": round(statistics.mean(r.regret for r in rs), 4),
                "perda_acuracia_max": round(max(r.regret for r in rs), 4),
                "testes_medio": round(statistics.mean(r.tests for r in rs), 1),
                "economia_testes_pct_media": round(statistics.mean(r.tests_saved_pct for r in rs), 1),
                "tempo_inferencia_s_medio": round(statistics.mean(r.inference_time_s for r in rs), 1),
                "custo_tokens_agente_medio": round(statistics.mean(r.policy_cost.get("tokens", 0) for r in rs), 1),
                "custo_segundos_agente_medio": round(
                    statistics.mean(r.policy_cost.get("seconds", 0.0) for r in rs), 2
                ),
                "chamadas_agente_total": sum(r.policy_cost.get("chamadas", 0) for r in rs),
                "fallbacks_agente_total": sum(r.policy_cost.get("fallbacks", 0) for r in rs),
            }
        )
    return rows
