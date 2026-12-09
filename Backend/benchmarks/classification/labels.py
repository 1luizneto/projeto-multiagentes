"""Rótulos da tarefa e normalização da resposta do modelo."""

import re
import unicodedata

POSITIVO = "positivo"
NEUTRO = "neutro"
NEGATIVO = "negativo"
LABELS = (POSITIVO, NEUTRO, NEGATIVO)

# Valor usado no relatório quando a resposta não pôde ser mapeada para
# exatamente um rótulo. Conta como erro na acurácia e no F1.
INVALID_LABEL = "invalido"

# Radicais aceitos para cada rótulo. Cobrem flexões em PT ("positiva",
# "negativos", "neutra") e as formas em inglês que alguns SLMs devolvem
# mesmo com instrução em português ("positive", "negative", "neutral").
_STEMS = (
    ("posit", POSITIVO),
    ("negat", NEGATIVO),
    ("neutr", NEUTRO),
)

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)


def rating_to_label(rating: int) -> str:
    """Converte a nota de 1 a 5 do B2W no rótulo de sentimento:
    1–2 negativo, 3 neutro, 4–5 positivo."""
    rating = int(rating)
    if rating not in (1, 2, 3, 4, 5):
        raise ValueError(f"Nota fora do intervalo 1–5: {rating}")
    if rating <= 2:
        return NEGATIVO
    if rating == 3:
        return NEUTRO
    return POSITIVO


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def normalize_prediction(raw: str | None) -> str | None:
    """Mapeia a resposta livre do modelo para um rótulo de `LABELS`.

    Regra (determinística e conservadora): procura os radicais de rótulo em
    todas as palavras da resposta. Se aparecer exatamente UM rótulo distinto,
    é ele. Se não aparecer nenhum, ou se aparecerem rótulos diferentes
    (resposta ambígua, ex.: "positivo ou neutro"), retorna None — a resposta
    é contada como inválida, nunca "adivinhada".
    """
    if not raw:
        return None
    text = _THINK_BLOCK.sub(" ", raw)
    text = _strip_accents(text).lower()
    found = set()
    for word in re.findall(r"[a-z]+", text):
        for stem, label in _STEMS:
            if word.startswith(stem):
                found.add(label)
    if len(found) == 1:
        return found.pop()
    return None
