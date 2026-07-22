# Quickstart: Validação de Execução Sequencial e Isolada

## Pré-requisitos

- Mesmos da US-10 (`specs/010-iniciar-execucao-benchmark/quickstart.md`): Docker rodando, servidor Django rodando, ao menos um modelo Ollama baixado.
- Um benchmark configurado com **2 ou mais perfis de hardware** (pra ter algo real pra observar troca de perfil).

## Cenários de Validação

### 1. Confirmar ausência de sobreposição via `docker ps` em tempo real

```bash
# Num terminal, inicia a execução:
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/executar/

# Em outro terminal, durante a execução, roda repetidamente:
watch -n 0.5 docker ps --filter ancestor=ollama/ollama
```

**Resultado esperado**: em nenhum momento aparece mais de 1 container `ollama/ollama` na lista — mesmo com múltiplos perfis na matriz.

---

### 2. Confirmar via logs que não houve sobreposição (auditoria)

Depois de uma execução completa, procura nos logs (JSON estruturado) pelas linhas de início/fim de container:

```bash
docker compose logs backend | grep -E "Container restrito iniciado|Container de serviço restrito finalizado"
```

**Resultado esperado**: cada linha de início tem um `container_id` correspondente a uma linha de fim posterior, na mesma ordem — nenhum início aparece antes do fim do container anterior.

---

### 3. Confirmar que a próxima célula só começa após a anterior ser persistida

```bash
curl "http://localhost:8000/api/v1/benchmarks/execucoes/?benchmark=<id>" | python -c "
import json, sys
execs = json.load(sys.stdin)
timestamps = [e['created_at'] for e in execs]
print('Ordem de criação:', timestamps == sorted(timestamps))
"
```

**Resultado esperado**: `True` — os registros de `Execution` são criados/atualizados em ordem estritamente crescente de tempo, sem duas células sendo processadas em paralelo.

---

### 4. Confirmar o aviso de documentação (FR-005)

```bash
grep -i "processos pesados" specs/010-iniciar-execucao-benchmark/quickstart.md
```

**Resultado esperado**: encontra o aviso nos Pré-requisitos, mencionando fechar processos pesados do host antes de coletar métricas.

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/test_executor.py execucao_benchmark/tests.py -v
```

O teste dedicado desta US (`test_...nunca_mais_de_um_container_ativo` ou nome equivalente, ver `tasks.md`) deve passar, junto com toda a suíte já existente da US-10, sem regressão.

## Status de validação (2026-07-22)

Cenários **1, 2 e 4** foram validados de ponta a ponta contra um servidor Django real, Docker real e Ollama real (modelo `llama3.2:1b` baixado no host) — não mockado:

- Benchmark criado com 2 perfis (`2cpu-1gb`, `2cpu-2gb`) e 1 modelo/prompt real.
- Execução real: perfil `2cpu-1gb` estourou OOM de verdade (1GB insuficiente para o `llama3.2:1b`), perfil `2cpu-2gb` completou com sucesso (`"Vento."`, 4 tokens, 17.8s) — validando também o reinício/continuidade entre perfis após falha de infraestrutura (US1/US2 na prática, não só em mock).
- Logs estruturados confirmaram ausência de sobreposição via `container_id`:
  - `e652af48b3ca...` iniciado `14:27:11`, finalizado `14:27:24`.
  - `5c6be52865f5...` iniciado somente `14:27:25` — **depois** do encerramento do container anterior.
- Cenário 4 (aviso de documentação) confirmado presente em `specs/010-iniciar-execucao-benchmark/quickstart.md`.

Cenário 3 (ordem de criação de `Execution` via `created_at`) não é discriminante na prática, pois todos os registros de uma execução são criados em lote (`bulk_create`) antes do processamento — a garantia real de não-sobreposição de processamento já é coberta rigorosamente pelos testes automatizados (T006/T007), não pelo timestamp de criação.
