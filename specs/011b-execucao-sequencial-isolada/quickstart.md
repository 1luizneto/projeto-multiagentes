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
