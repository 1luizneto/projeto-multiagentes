# Quickstart: Validação de Avaliar Qualidade das Respostas

## Pré-requisitos

- Django server ativo (`python manage.py runserver`), sem dependência de Docker/Ollama rodando **para a avaliação em si** — ela lê apenas execuções já concluídas e chama o Gemini via HTTP.
- Variável de ambiente `GEMINI_API_KEY` configurada no backend (chave de uma conta Gemini real, fornecida pelo usuário) — sem ela, o endpoint de avaliação recusa (FR-005, cenário 4 abaixo).
- Opcional: `GEMINI_MODEL` (default `gemini-2.5-flash`, research.md Decisão 8).
- Um benchmark já executado com pelo menos:
  - 1 execução `COMPLETED` cujo prompt tem `expected_response` preenchido (elegível);
  - 1 execução `COMPLETED` cujo prompt NÃO tem `expected_response` (para exercitar `missing_ground_truth`);
  - idealmente 1 execução não-`COMPLETED` (`FAILED`/`TIMEOUT`/`SKIPPED`) para exercitar `not_completed`.
  - Os benchmarks criados durante a validação da US-10/US-13b (`specs/010-iniciar-execucao-benchmark/quickstart.md`) servem de base — só garantir que ao menos um prompt usado tenha gabarito cadastrado (feature 006c).

## Cenários de Validação

### 1. Avaliar um benchmark pela primeira vez

```bash
curl -X POST "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/avaliar/" \
  -H "Content-Type: application/json" -d '{}'
```

**Resultado esperado**: `evaluated` traz uma entrada por execução elegível, com `score`/`rationale` vindos do Gemini; `missing_ground_truth`/`not_completed` listam as inelegíveis com o motivo; `kept`/`failures` vazios (nada avaliado antes, nenhuma falha). Cada entrada de `evaluated` gera um registro `ResponseEvaluation` novo no banco.

---

### 2. Consultar as avaliações já feitas (sem custo novo)

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/avaliacoes/"
```

**Resultado esperado**: `current` reflete exatamente o que foi avaliado no passo 1 — mesmos `score`/`rationale` — sem nenhuma nova chamada ao Gemini (SC-003; confirmar observando os logs do backend, nenhuma linha de chamada HTTP externa nova).

---

### 3. Repetir a avaliação sem forçar reavaliação (padrão)

```bash
curl -X POST "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/avaliar/" \
  -H "Content-Type: application/json" -d '{}'
```

**Resultado esperado**: as mesmas execuções do passo 1 aparecem em `kept` (não `evaluated`) — nenhuma nova chamada ao juiz para elas (FR-002, US1 Acceptance Scenario 6). `ResponseEvaluation.objects.count()` não muda para essas execuções.

---

### 4. Forçar reavaliação

```bash
curl -X POST "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/avaliar/" \
  -H "Content-Type: application/json" -d '{"forcar_reavaliacao": true}'
```

**Resultado esperado**: as execuções já avaliadas aparecem em `evaluated` de novo (reprocessadas) — um **novo** registro `ResponseEvaluation` é criado por execução, o anterior continua no banco (histórico, FR-008). `GET .../avaliacoes/` (passo 2) passa a refletir o registro mais recente.

---

### 5. Tentar avaliar sem `GEMINI_API_KEY` configurada

Remover/comentar `GEMINI_API_KEY` do ambiente e reiniciar o server.

```bash
curl -X POST "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/avaliar/" \
  -H "Content-Type: application/json" -d '{}'
```

**Resultado esperado**: `400 Bad Request`, mensagem clara indicando que a chave não está configurada (FR-005) — nenhuma execução processada, nenhuma chamada ao Gemini.

---

### 6. Avaliar um benchmark inexistente

```bash
curl -X POST "http://localhost:8000/api/v1/benchmarks/benchmarks/00000000-0000-0000-0000-000000000000/avaliar/" \
  -H "Content-Type: application/json" -d '{}'
```

**Resultado esperado**: `404 Not Found`.

---

### 7. Ver a nota real na comparação (US-21) e na exportação (US-19)

Após avaliar (passo 1), comparar o benchmark com outro e exportá-lo:

```bash
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/comparar/?benchmark_a=<id>&benchmark_b=<outro_id>"
curl "http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/exportar-resultados/"
```

**Resultado esperado**: `metrics.quality.avg_score` na comparação e `results[].quality_evaluation` na exportação refletem a avaliação real do Gemini (mesmo `score`/`rationale` do passo 1) — nunca mais o proxy de sobreposição de texto (FR-010/FR-011, SC-005). Para execuções sem nenhuma avaliação, `quality_evaluation` vem `null` (nunca zerado/inventado).

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/test_gemini_judge_client.py tests/benchmarks/test_quality_judge_service.py tests/benchmarks/test_api.py tests/benchmarks/test_benchmark_comparison_service.py tests/benchmarks/test_results_export_service.py -v
```

Cobre, sem nenhuma chamada real ao Gemini (client HTTP sempre mockado):

- `GeminiJudgeClient`: monta a requisição corretamente, parseia `score`/`rationale` da resposta, propaga erro de rede/JSON malformado como exceção (para o isolamento de falha do serviço).
- `QualityJudgeService`: classificação correta em `evaluated`/`kept`/`missing_ground_truth`/`not_completed`/`failures`; padrão skip vs. `forcar_reavaliacao`; uma falha isolada não aborta as demais execuções elegíveis.
- Contrato HTTP dos dois endpoints novos (`avaliar`/`avaliacoes`): 200/400/404, corpo opcional, `forcar_reavaliacao`.
- `BenchmarkComparisonService`/`ResultsExportService`: bloco de qualidade passa a vir de `ResponseEvaluation` (avaliação corrente), `available_*`/`null` corretos quando não há avaliação.
