"""Planejamento adaptativo de testes.

Compara estratégias que decidem quais modelos continuar testando — o script
exaustivo, regras simples (halving e racing) e o agente Gemini —
reproduzindo uma rodada exaustiva já gravada. Ver docs/planejamento-adaptativo.md.
"""

from .agent import AgentPolicy, GeminiPlannerClient, LLMResponse, parse_decision, render_state
from .environment import Observation, ReplayEnvironment, observation_from_row
from .policies import (
    POLICIES,
    Decision,
    ExhaustivePolicy,
    ModelStats,
    PlanningState,
    RacingPolicy,
    SuccessiveHalvingPolicy,
    rank_models,
)
from .runner import PlanningResult, ground_truth, run_policy, simulate, summarize

__all__ = [
    "AgentPolicy",
    "GeminiPlannerClient",
    "LLMResponse",
    "parse_decision",
    "render_state",
    "POLICIES",
    "Decision",
    "ExhaustivePolicy",
    "ModelStats",
    "Observation",
    "PlanningResult",
    "PlanningState",
    "RacingPolicy",
    "ReplayEnvironment",
    "SuccessiveHalvingPolicy",
    "ground_truth",
    "observation_from_row",
    "rank_models",
    "run_policy",
    "simulate",
    "summarize",
]
