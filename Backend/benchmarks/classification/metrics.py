"""Métricas de classificação, sem dependências externas.

Implementadas à mão (são poucas linhas) para não adicionar scikit-learn à
imagem do backend; os testes conferem os valores contra exemplos calculados
manualmente.
"""

from typing import Any, Iterable, Sequence

from .labels import INVALID_LABEL, LABELS


def classification_metrics(
    y_true: Sequence[str],
    y_pred: Sequence[str | None],
    labels: Iterable[str] = LABELS,
) -> dict[str, Any]:
    """Acurácia, F1 macro, precisão/recall/F1 por classe e matriz de confusão.

    `y_pred` pode conter None (resposta inválida). Uma predição inválida é
    sempre um erro: conta como falso negativo da classe verdadeira e não gera
    falso positivo em nenhuma classe. A matriz de confusão ganha a coluna
    `INVALID_LABEL` para deixar essas respostas visíveis.
    """
    if len(y_true) != len(y_pred):
        raise ValueError("y_true e y_pred precisam ter o mesmo tamanho.")
    labels = tuple(labels)
    n = len(y_true)

    if n == 0:
        return {
            "n": 0,
            "correct": 0,
            "accuracy": None,
            "macro_f1": None,
            "invalid": 0,
            "invalid_rate": None,
            "per_class": {
                label: {"precision": None, "recall": None, "f1": None, "support": 0}
                for label in labels
            },
            "confusion": {},
        }

    preds = [p if p is not None else INVALID_LABEL for p in y_pred]
    correct = sum(1 for t, p in zip(y_true, preds) if t == p)
    invalid = sum(1 for p in preds if p == INVALID_LABEL)

    per_class: dict[str, dict[str, Any]] = {}
    for label in labels:
        tp = sum(1 for t, p in zip(y_true, preds) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, preds) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, preds) if t == label and p != label)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if (precision + recall)
            else 0.0
        )
        per_class[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": tp + fn,
        }

    confusion: dict[str, dict[str, int]] = {
        t: {p: 0 for p in (*labels, INVALID_LABEL)} for t in labels
    }
    for t, p in zip(y_true, preds):
        if t in confusion:
            confusion[t][p if p in confusion[t] else INVALID_LABEL] += 1

    return {
        "n": n,
        "correct": correct,
        "accuracy": correct / n,
        "macro_f1": sum(c["f1"] for c in per_class.values()) / len(labels),
        "invalid": invalid,
        "invalid_rate": invalid / n,
        "per_class": per_class,
        "confusion": confusion,
    }
