"""Sprint 03 — tarefa de classificação de sentimento (B2W-Reviews01).

Transforma o benchmark de SLMs numa avaliação com medida objetiva de
qualidade: cada avaliação de produto tem um rótulo de referência
(positivo/neutro/negativo) e a resposta do modelo é comparada a ele de forma
determinística — sem LLM juiz. Ver docs/sprint-03.md.
"""

from .labels import LABELS, INVALID_LABEL, normalize_prediction, rating_to_label
from .metrics import classification_metrics
from .dataset import (
    DEFAULT_SAMPLE_PATH,
    PROMPT_TEMPLATE,
    SampleItem,
    build_balanced_sample,
    file_sha256,
    read_sample,
    render_prompt,
    select_balanced_subset,
    write_sample,
)

__all__ = [
    "LABELS",
    "INVALID_LABEL",
    "normalize_prediction",
    "rating_to_label",
    "classification_metrics",
    "DEFAULT_SAMPLE_PATH",
    "PROMPT_TEMPLATE",
    "SampleItem",
    "build_balanced_sample",
    "file_sha256",
    "read_sample",
    "render_prompt",
    "select_balanced_subset",
    "write_sample",
]
