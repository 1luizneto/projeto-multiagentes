"""Amostra fixa do B2W-Reviews01 e template de prompt.

A amostra usada nos experimentos fica versionada no repositório
(`data/b2w_sentimento_300.csv`), para que toda rodada use exatamente as
mesmas entradas. `build_balanced_sample` regenera essa amostra a partir do
CSV completo do B2W, de forma determinística (mesma semente → mesmo arquivo).
"""

import csv
import hashlib
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .labels import LABELS, rating_to_label

DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_SAMPLE_PATH = DATA_DIR / "b2w_sentimento_300.csv"

# Limites de tamanho do texto: descartam avaliações vazias/curtíssimas
# ("ok") e muito longas, que só aumentariam o tempo de prompt eval em CPU
# sem mudar a natureza da tarefa.
MIN_TEXT_CHARS = 20
MAX_TEXT_CHARS = 600

PROMPT_TEMPLATE = (
    "Classifique o sentimento da avaliação de produto abaixo.\n"
    "Responda com apenas uma palavra: positivo, neutro ou negativo.\n"
    "\n"
    "Avaliação: {texto}\n"
    "\n"
    "Sentimento:"
)

SAMPLE_FIELDS = ("id", "rating", "label", "text")


@dataclass(frozen=True)
class SampleItem:
    id: str
    rating: int
    label: str
    text: str


def render_prompt(text: str, template: str = PROMPT_TEMPLATE) -> str:
    return template.format(texto=" ".join(text.split()))


def _clean_text(text: str | None) -> str:
    return " ".join((text or "").split())


def build_balanced_sample(
    source_csv: Path,
    per_class: int = 100,
    seed: int = 42,
) -> list[SampleItem]:
    """Lê o CSV completo do B2W e sorteia `per_class` avaliações por rótulo.

    Passos: descarta textos fora de [MIN_TEXT_CHARS, MAX_TEXT_CHARS] e textos
    repetidos; agrupa por rótulo; ordena cada grupo pelo texto (o sorteio não
    depende da ordem do arquivo de origem); sorteia com `random.Random(seed)`;
    embaralha o resultado final com a mesma semente e numera b2w-0001...
    """
    by_label: dict[str, list[tuple[int, str]]] = {label: [] for label in LABELS}
    seen: set[str] = set()
    with open(source_csv, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            text = _clean_text(row.get("review_text"))
            if not (MIN_TEXT_CHARS <= len(text) <= MAX_TEXT_CHARS):
                continue
            if text in seen:
                continue
            try:
                rating = int(float(row.get("overall_rating") or ""))
                label = rating_to_label(rating)
            except ValueError:
                continue
            seen.add(text)
            by_label[label].append((rating, text))

    rng = random.Random(seed)
    chosen: list[tuple[int, str, str]] = []
    for label in LABELS:
        pool = sorted(by_label[label], key=lambda item: item[1])
        if len(pool) < per_class:
            raise ValueError(
                f"Rótulo '{label}' tem só {len(pool)} avaliações válidas;"
                f" pedido: {per_class}."
            )
        for rating, text in rng.sample(pool, per_class):
            chosen.append((rating, label, text))
    rng.shuffle(chosen)

    return [
        SampleItem(id=f"b2w-{i:04d}", rating=rating, label=label, text=text)
        for i, (rating, label, text) in enumerate(chosen, start=1)
    ]


def write_sample(items: Iterable[SampleItem], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SAMPLE_FIELDS, lineterminator="\n")
        writer.writeheader()
        for item in items:
            writer.writerow(
                {"id": item.id, "rating": item.rating, "label": item.label, "text": item.text}
            )


def read_sample(path: Path = DEFAULT_SAMPLE_PATH) -> list[SampleItem]:
    with open(path, encoding="utf-8", newline="") as f:
        items = [
            SampleItem(
                id=row["id"],
                rating=int(row["rating"]),
                label=row["label"],
                text=row["text"],
            )
            for row in csv.DictReader(f)
        ]
    for item in items:
        if item.label not in LABELS:
            raise ValueError(f"Rótulo desconhecido na amostra: {item.label!r} ({item.id})")
    return items


def select_balanced_subset(items: list[SampleItem], limit: int | None) -> list[SampleItem]:
    """Recorte balanceado para rodadas curtas (ex.: teste de fumaça com 30).

    Pega os primeiros itens de cada rótulo na ordem do arquivo até completar
    `limit` (distribuído o mais igualmente possível), preservando a ordem
    original. Sem `limit`, devolve a amostra inteira.
    """
    if limit is None or limit >= len(items):
        return list(items)
    if limit < 1:
        raise ValueError("limit deve ser >= 1.")
    quota = {label: limit // len(LABELS) for label in LABELS}
    for label in LABELS[: limit % len(LABELS)]:
        quota[label] += 1
    selected = []
    for item in items:
        if quota.get(item.label, 0) > 0:
            selected.append(item)
            quota[item.label] -= 1
    return selected


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()
