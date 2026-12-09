"""Planejamento adaptativo: ambiente de replay, políticas e runner."""

import csv
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from benchmarks.classification.planning import (
    Decision,
    ExhaustivePolicy,
    ModelStats,
    Observation,
    RacingPolicy,
    ReplayEnvironment,
    SuccessiveHalvingPolicy,
    observation_from_row,
    rank_models,
    run_policy,
    simulate,
    summarize,
)

N_ITEMS = 200


def _rows(accuracies: dict[str, float], latencies: dict[str, float], n: int = N_ITEMS, fail_every: int = 0):
    """Rodada sintética: o modelo acerta exatamente round(acc * n) itens,
    espalhados pela lista (a cada passo fixo), e tem latência constante."""
    rows = []
    for model, acc in accuracies.items():
        hits = round(acc * n)
        hit_idx = {round(k * n / hits) for k in range(hits)} if hits else set()
        for i in range(n):
            failed = fail_every and i % fail_every == 0
            rows.append(
                {
                    "modelo": model,
                    "perfil": "2cpu-4gb",
                    "item_id": f"b2w-{i:04d}",
                    "rotulo_referencia": "positivo",
                    "status": "TIMEOUT" if failed else "COMPLETED",
                    "acertou": "" if failed else str(i in hit_idx),
                    "cold_start": str(i == 0),
                    "latencia_s": "" if failed else str(latencies[model] * (10 if i == 0 else 1)),
                }
            )
    return rows


@pytest.fixture
def env():
    return ReplayEnvironment.from_rows(
        _rows({"a:1b": 0.85, "b:1b": 0.70, "c:2b": 0.50}, {"a:1b": 1.0, "b:1b": 0.5, "c:2b": 2.0})
    )


# --- observações e estatísticas ---------------------------------------------


def test_observation_from_csv_strings():
    obs = observation_from_row(
        {"modelo": "m", "item_id": "x", "status": "COMPLETED", "acertou": "True", "latencia_s": "1.5", "cold_start": "False"}
    )
    assert obs.correct and obs.ok and obs.latency_s == 1.5 and not obs.cold_start


def test_failure_counts_as_error():
    obs = observation_from_row({"modelo": "m", "item_id": "x", "status": "TIMEOUT", "acertou": "", "latencia_s": ""})
    assert not obs.correct and not obs.ok and obs.latency_s is None


def test_stats_ignore_cold_and_failed_latency():
    obs = [
        Observation("m", "1", "positivo", "COMPLETED", True, 30.0, cold_start=True),
        Observation("m", "2", "positivo", "COMPLETED", False, 1.0),
        Observation("m", "3", "positivo", "COMPLETED", True, 3.0),
        Observation("m", "4", "positivo", "TIMEOUT", False, None),
    ]
    s = ModelStats.from_observations("m", obs)
    assert (s.n, s.correct, s.failures) == (4, 2, 1)
    assert s.accuracy == 0.5
    assert s.median_latency_s == 2.0


def test_wilson_interval_known_value():
    s = ModelStats(model="m", n=100, correct=80)
    low, high = s.wilson_interval()
    assert low == pytest.approx(0.7112, abs=1e-3)
    assert high == pytest.approx(0.8666, abs=1e-3)
    assert ModelStats(model="m").wilson_interval() == (0.0, 1.0)


def test_rank_by_accuracy_then_latency():
    stats = {
        "lento": ModelStats("lento", n=10, correct=8, latencies=[2.0]),
        "rapido": ModelStats("rapido", n=10, correct=8, latencies=[1.0]),
        "ruim": ModelStats("ruim", n=10, correct=5, latencies=[0.1]),
    }
    assert rank_models(stats) == ["rapido", "lento", "ruim"]


# --- ambiente --------------------------------------------------------------


def test_replay_uses_only_common_items():
    rows = _rows({"a": 0.5, "b": 0.5}, {"a": 1.0, "b": 1.0}, n=5)
    rows = [r for r in rows if not (r["modelo"] == "b" and r["item_id"] == "b2w-0004")]
    env = ReplayEnvironment.from_rows(rows)
    assert len(env.items()) == 4


def test_replay_requires_profile_when_csv_has_many(tmp_path):
    rows = _rows({"a": 0.5}, {"a": 1.0}, n=3)
    rows += [dict(r, perfil="4cpu-4gb") for r in rows]
    path = tmp_path / "execucoes.csv"
    _write(path, rows)
    with pytest.raises(ValueError, match="mais de um perfil"):
        ReplayEnvironment.from_csv(path)
    assert len(ReplayEnvironment.from_csv(path, "4cpu-4gb").items()) == 3


# --- políticas -------------------------------------------------------------


def test_exhaustive_tests_everything_and_picks_best(env):
    r = run_policy(env, ExhaustivePolicy(), seed=0)
    assert r.tests == r.exhaustive_tests == 3 * N_ITEMS
    assert r.chosen == r.best == "a:1b"
    assert r.regret == 0.0 and r.tests_saved_pct == 0.0


def test_exhaustive_is_seed_independent(env):
    assert {run_policy(env, ExhaustivePolicy(), seed=s).chosen for s in range(5)} == {"a:1b"}


def test_halving_saves_tests_and_usually_finds_clear_winner(env):
    results = simulate(env, [SuccessiveHalvingPolicy(initial_batch=20)], range(50))
    # rodada 0: 3 modelos × 20; rodada 1: 2 modelos × 40; aí sobra um.
    assert {r.tests for r in results} == {3 * 20 + 2 * 40}
    # Com amostra pequena o halving às vezes erra (ruído de amostragem):
    # é justamente o risco que a comparação entre estratégias mede.
    assert sum(r.correct_choice for r in results) / len(results) >= 0.9


def test_racing_stops_early_with_confidence(env):
    results = simulate(env, [RacingPolicy(batch=20, min_items=40)], range(50))
    assert all(r.correct_choice for r in results)
    assert all(r.tests < r.exhaustive_tests for r in results)
    assert all(r.decisions[-1]["parar"] and len(r.decisions[-1]["ativos"]) == 1 for r in results)


def test_racing_keeps_testing_when_models_are_tied():
    tied = ReplayEnvironment.from_rows(_rows({"a": 0.8, "b": 0.8}, {"a": 1.0, "b": 1.0}))
    r = run_policy(tied, RacingPolicy(batch=20, min_items=40), seed=0)
    # Sem diferença real, o racing não consegue separar e usa todos os itens.
    assert r.tests == r.exhaustive_tests
    assert r.regret == 0.0


def test_failures_are_counted(env):
    failing = ReplayEnvironment.from_rows(
        _rows({"a": 0.9, "b": 0.6}, {"a": 1.0, "b": 1.0}, fail_every=10)
    )
    r = run_policy(failing, ExhaustivePolicy())
    assert r.failures == 2 * N_ITEMS // 10


def test_policy_cost_is_accumulated(env):
    class CostlyPolicy:
        name = "agente-falso"

        def decide(self, state):
            return Decision(
                keep=list(state.active), batch_size=100, stop=state.round == 2,
                cost={"tokens": 500, "seconds": 1.5},
            )

    r = run_policy(env, CostlyPolicy())
    assert r.policy_cost == {"tokens": 1500, "seconds": 4.5}
    assert r.as_row()["custo_tokens_agente"] == 1500


def test_policy_that_drops_everyone_is_rejected(env):
    class Broken:
        name = "quebrada"

        def decide(self, state):
            return Decision(keep=[])

    with pytest.raises(ValueError, match="descartou todos"):
        run_policy(env, Broken())


def test_summarize_one_row_per_policy(env):
    results = simulate(env, [ExhaustivePolicy(), SuccessiveHalvingPolicy()], range(5))
    summary = {s["estrategia"]: s for s in summarize(results)}
    assert set(summary) == {"exaustivo", "halving"}
    assert summary["exaustivo"]["taxa_escolha_correta"] == 1.0
    assert summary["halving"]["economia_testes_pct_media"] > 0


# --- comando ---------------------------------------------------------------


def _write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_simulate_planning_command(tmp_path):
    path = tmp_path / "execucoes.csv"
    _write(path, _rows({"a:1b": 0.85, "b:1b": 0.70, "c:2b": 0.50}, {"a:1b": 1.0, "b:1b": 0.5, "c:2b": 2.0}))
    out = StringIO()
    call_command("simulate_planning", str(path), "--seeds", "4", stdout=out)

    assert "exaustivo" in out.getvalue()
    with open(tmp_path / "simulacao_resumo.csv", encoding="utf-8") as f:
        summary = list(csv.DictReader(f))
    assert [s["estrategia"] for s in summary] == ["exaustivo", "halving", "racing"]
    with open(tmp_path / "simulacao.csv", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 3 * 4
    assert (tmp_path / "simulacao_decisoes.json").exists()


def test_simulate_planning_missing_file(tmp_path):
    with pytest.raises(CommandError, match="não encontrado"):
        call_command("simulate_planning", str(tmp_path / "nada.csv"))
