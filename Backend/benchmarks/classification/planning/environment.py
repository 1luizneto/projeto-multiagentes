"""Ambiente de avaliação usado pelas estratégias de planejamento.

Uma estratégia só enxerga o ambiente por `run(modelo, item)`: pede um teste
e recebe a observação. O `ReplayEnvironment` responde a partir de uma rodada
exaustiva já executada (`execucoes.csv`), o que permite comparar estratégias
offline, sobre exatamente os mesmos resultados, sem rodar modelos de novo.
Um ambiente "ao vivo" (que chama o executor de verdade) pode implementar a
mesma interface depois.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Protocol

COMPLETED = "COMPLETED"


@dataclass(frozen=True)
class Observation:
    """Resultado de um teste (um modelo respondendo a um item)."""

    model: str
    item_id: str
    label: str
    status: str
    correct: bool
    latency_s: float | None = None
    cold_start: bool = False
    peak_ram_mb: float | None = None

    @property
    def ok(self) -> bool:
        return self.status == COMPLETED


class Environment(Protocol):
    def models(self) -> list[str]: ...

    def items(self) -> list[str]: ...

    def run(self, model: str, item_id: str) -> Observation: ...


def _to_float(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "sim", "yes")


def observation_from_row(row: dict) -> Observation:
    """Converte uma linha de `execucoes.csv` (ou o dict equivalente de
    `build_execution_rows`). Falha e timeout contam como erro (`correct=False`)."""
    status = str(row.get("status") or "")
    return Observation(
        model=str(row["modelo"]),
        item_id=str(row["item_id"]),
        label=str(row.get("rotulo_referencia") or ""),
        status=status,
        correct=status == COMPLETED and _to_bool(row.get("acertou")),
        latency_s=_to_float(row.get("latencia_s")),
        cold_start=_to_bool(row.get("cold_start")),
        peak_ram_mb=_to_float(row.get("pico_ram_mb")),
    )


class ReplayEnvironment:
    """Responde aos testes com os resultados de uma rodada exaustiva.

    Só entram os itens que todos os modelos têm, para que nenhuma estratégia
    peça um teste que não existe na rodada gravada.
    """

    def __init__(self, observations: Iterable[Observation]):
        table: dict[str, dict[str, Observation]] = {}
        for obs in observations:
            table.setdefault(obs.model, {})[obs.item_id] = obs
        if not table:
            raise ValueError("Nenhuma observação para reproduzir.")
        self._table = table
        self._models = sorted(table)
        common = set.intersection(*(set(v) for v in table.values()))
        if not common:
            raise ValueError("Os modelos não têm itens em comum.")
        self._items = sorted(common)

    @classmethod
    def from_rows(cls, rows: Iterable[dict], profile: str | None = None) -> "ReplayEnvironment":
        rows = [r for r in rows if profile is None or r.get("perfil") == profile]
        return cls(observation_from_row(r) for r in rows)

    @classmethod
    def from_csv(cls, path: Path | str, profile: str | None = None) -> "ReplayEnvironment":
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        profiles = {r.get("perfil") for r in rows}
        if profile is None and len(profiles) > 1:
            raise ValueError(
                f"A rodada tem mais de um perfil ({', '.join(sorted(map(str, profiles)))});"
                " escolha um com --profile."
            )
        return cls.from_rows(rows, profile)

    def models(self) -> list[str]:
        return list(self._models)

    def items(self) -> list[str]:
        return list(self._items)

    def run(self, model: str, item_id: str) -> Observation:
        return self._table[model][item_id]

    def all_observations(self, model: str) -> list[Observation]:
        return [self._table[model][i] for i in self._items]
