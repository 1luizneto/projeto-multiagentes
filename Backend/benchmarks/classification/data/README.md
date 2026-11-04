# Amostra B2W-Reviews01 (sentimento, 300 itens)

`b2w_sentimento_300.csv` é uma amostra balanceada (100 por rótulo) do corpus
**B2W-Reviews01**, de avaliações de produtos da Americanas.com coletadas entre
janeiro e maio de 2018.

- Origem: https://github.com/americanas-tech/b2w-reviews01 (arquivo `B2W-Reviews01.csv`)
- Créditos: **B2W Digital**
- Licença: [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
  Esta amostra é um trabalho derivado e é distribuída sob a mesma licença,
  só para uso não comercial (projeto acadêmico).
- Referência: Real, L.; Oshiro, M.; Mafra, A. *B2W-Reviews01: an open product
  reviews corpus*. STIL 2019.

## Como a amostra foi gerada

```bash
python manage.py build_b2w_sample --source B2W-Reviews01.csv --per-class 100 --seed 42
```

- Rótulo derivado de `overall_rating`: 1–2 → `negativo`, 3 → `neutro`, 4–5 → `positivo`.
- Só `review_text`, com espaços normalizados, entre 20 e 600 caracteres, e sem textos duplicados.
- O sorteio usa semente fixa (42) e não depende da ordem do arquivo de origem.

| Arquivo | SHA-256 |
|---|---|
| `B2W-Reviews01.csv` (origem) | `821fb0bf9f7230b0fba4e4f9fadd75a66d1a9ff0b1657810791d33007eb2ab38` |
| `b2w_sentimento_300.csv` | `bd59f537367bd4c9d9b32f3ff8c5b995ccb31a81ed183bff842c23771622c2b5` |

## Colunas

| coluna | descrição |
|---|---|
| `id` | identificador estável (`b2w-0001` …), usado como rótulo do prompt no benchmark |
| `rating` | nota original (1–5) |
| `label` | rótulo de referência (`positivo`, `neutro`, `negativo`) |
| `text` | texto da avaliação |

Ruído conhecido: a nota é dada pelo próprio cliente, e às vezes ela avalia a
entrega e não o texto. Por exemplo, há nota 1 em "ainda não recebi o
produto". Esse ruído afeta todos os modelos igualmente, mas limita a
acurácia máxima possível.
