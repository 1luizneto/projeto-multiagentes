# Quickstart: Avaliação de Qualidade em Lote

Valida, de ponta a ponta, que a avaliação de um benchmark com várias execuções
elegíveis passa a usar poucas requisições ao invés de uma por execução, mantendo
o isolamento de falha (US1/US2/US3 do spec.md).

## Pré-requisitos

- Backend rodando localmente (`Backend/`), venv ativado, migrações aplicadas.
- `GEMINI_API_KEY` configurada no `.env` da raiz do repositório (US-22 já exige
  isso — sem chave, `/avaliar/` continua recusando com erro, comportamento
  inalterado).
- Um `BenchmarkConfig` com pelo menos ~15 execuções `COMPLETED` cujos prompts
  tenham `expected_response` preenchido (gera mais de 1 lote com o padrão de 10).

## Cenário 1 — Caminho feliz: lotes reduzem o número de requisições (US1)

1. Disparar a avaliação do benchmark: `POST /api/v1/benchmarks/{id}/avaliar/`.
2. Observar os logs estruturados do backend durante a chamada.
3. **Esperado**: para N execuções elegíveis nunca avaliadas, o número de
   requisições HTTP ao Gemini é `ceil(N / GEMINI_JUDGE_BATCH_SIZE)`, não `N`
   (contrato em `contracts/judge-batch.md`).
4. Consultar a resposta do endpoint: todas as N execuções aparecem em
   `evaluated`, `failures` vazio.

## Cenário 2 — Item ausente no meio de um lote não derruba o lote (US2)

1. Com um mock/stub do Gemini que, para um lote de 10, omite o `execution_id`
   de 1 item na resposta (ou devolve `score` fora de `[0.0, 1.0]` para ele).
2. Disparar a avaliação.
3. **Esperado**: 9 execuções aparecem em `evaluated` com `ResponseEvaluation`
   persistida; a 10ª aparece isolada em `failures`.

## Cenário 3 — Falha de um lote inteiro não impede os demais (US3)

1. Com um mock/stub do Gemini que falha de forma definitiva (ex.: erro de rede,
   ou 429 esgotado) só para o 2º de 3 lotes.
2. Disparar a avaliação.
3. **Esperado**: todas as execuções do 2º lote aparecem em `failures`; as
   execuções dos lotes 1 e 3 aparecem em `evaluated`.

## Cenário 4 — Reavaliação forçada continua excluindo `kept` do loteamento

1. Avaliar um benchmark uma vez (todas viram `evaluated`).
2. Disparar de novo com `force=false` (padrão): nenhuma requisição nova ao
   Gemini deve ocorrer, todas aparecem em `kept`.
3. Disparar com `force=true`: as mesmas execuções voltam a ser loteadas e
   reavaliadas, aparecendo em `evaluated` (novo `ResponseEvaluation`, histórico
   preservado — comportamento US-22 inalterado).

## Verificação automatizada equivalente

Os cenários acima são cobertos por testes automatizados (não é necessário rodar
manualmente para validar a implementação):

- `Backend/tests/benchmarks/test_gemini_judge_client.py` — `judge_batch()`
  isolado (sucesso, item ausente/inválido, `execution_id` alucinado, lote
  ilegível, JSON válido em formato inesperado).
- `Backend/tests/benchmarks/test_quality_judge_service.py` — integração do
  chunking e do isolamento de falha por item/por lote em
  `evaluate_benchmark()`.

Rodar: `Backend/venv/Scripts/python.exe -m pytest Backend/tests/benchmarks/test_gemini_judge_client.py Backend/tests/benchmarks/test_quality_judge_service.py -v`
