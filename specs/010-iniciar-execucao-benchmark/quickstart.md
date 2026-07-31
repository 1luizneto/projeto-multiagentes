# Quickstart: Validação da Execução de Benchmark com Perfis de Hardware

## Pré-requisitos

- Docker daemon rodando no host (necessário para os containers restritos por perfil)
- Django server rodando: `cd Backend && python manage.py runserver` (o `post_migrate` signal já popula os 6 perfis-base automaticamente, ver `hardware_profiles/apps.py`)
- Ollama instalado no host com ao menos um modelo já baixado (`ollama pull llama3` ou similar) — o container restrito monta os modelos já existentes, não baixa de novo (ver `research.md`, Decisão 3)
- Um `SlmModel` cadastrado (US-05) apontando pra esse modelo já baixado, com `is_downloaded=True`
- ⚠️ Feche processos pesados do host (outros containers, builds, jogos, etc.) antes de iniciar a coleta de métricas — CPU/RAM concorrentes fora do benchmark contaminam as medições de consumo de recursos (US-15) e de tempo de resposta.

## Cenários de Validação

### 1. Criar uma configuração de benchmark com 2 perfis de hardware

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "bench-quickstart",
    "number_of_executions": 2,
    "slm_models": ["<uuid-do-modelo>"],
    "hardware_profiles": [1, 2],
    "generation_parameters": {},
    "prompts": [{"label": "p1", "text": "Diga oi em uma palavra."}]
  }'
```

**Resultado esperado**: HTTP 201, resposta inclui `hardware_profiles` com os 2 perfis expandidos.

---

### 2. Tentar criar um benchmark sem nenhum perfil (deve ser rejeitado)

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{"name": "bench-sem-perfil", "slm_models": ["<uuid-do-modelo>"], "hardware_profiles": [], "generation_parameters": {}, "prompts": [{"label": "p1", "text": "oi"}]}'
```

**Resultado esperado**: HTTP 400, mensagem indicando que ao menos um perfil é obrigatório.

---

### 3. Tentar associar mais de 5 perfis (deve ser rejeitado)

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{"name": "bench-muitos-perfis", "slm_models": ["<uuid-do-modelo>"], "hardware_profiles": [1,2,3,4,5,6], "generation_parameters": {}, "prompts": [{"label": "p1", "text": "oi"}]}'
```

**Resultado esperado**: HTTP 400, mensagem indicando o limite máximo (5) de perfis por benchmark.

---

### 4. Iniciar a execução

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id-do-passo-1>/executar/
```

**Resultado esperado**: HTTP 200. Internamente: um container Ollama restrito é criado para o perfil 1, processa suas células (1 modelo × 1 prompt × 2 repetições), é encerrado, depois o mesmo se repete para o perfil 2 — nunca os dois containers rodando ao mesmo tempo (execução sequencial).

**Nota**: se o Docker não estiver rodando no host, a resposta é HTTP 503 em vez de 200 — validado nesta sessão de implementação (o SDK `docker` pode levar ~20-40s para retornar esse erro no Windows quando o daemon está desligado, por causa do timeout de conexão do named pipe; não é um travamento, apenas lento).

---

### 5. Consultar o progresso durante/depois da execução

```bash
curl http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/progresso/
```

**Resultado esperado**: `total_executions` = 1 modelo × 2 perfis × 1 prompt × 2 repetições = **4**.

---

### 6. Consultar os resultados e conferir o perfil de cada execução

```bash
curl http://localhost:8000/api/v1/benchmarks/execucoes/?benchmark=<id>
```

**Resultado esperado**: 4 execuções, cada uma com `hardware_profile`/`hardware_profile_name` preenchidos (perfil 1 ou perfil 2, nunca nulo), `response_time`/`generated_tokens`/`metrics` continuam preenchidos normalmente (US-14/15 preservadas).

---

### 7. Tentar iniciar a execução de um benchmark já em execução

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/executar/
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/executar/
```

**Resultado esperado**: a segunda chamada retorna HTTP 409 (comportamento já existente, preservado).

---

### 8. Solicitar estratégia paralela com perfis associados (deve ser ignorada)

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id-com-perfis>/executar/ \
  -H "Content-Type: application/json" \
  -d '{"strategy": "PARALLEL_4"}'
```

**Resultado esperado**: execução roda sequencial mesmo assim (verificável pelos containers nunca coexistindo — checar `docker ps` durante a execução, ou pelos timestamps de início/fim de cada `Execution` não se sobreporem).

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/ execucao_benchmark/tests.py -v
```

Todos os testes existentes (US-05 a US-09, US-11, US-14, US-15) + os novos casos desta US (matriz com perfis, limite de perfis, execução sequencial forçada, OOM sem retry, persistência de `hardware_profile`) devem passar.

## Status de validação (2026-07-13)

Cenários **1, 2 e 3** foram validados de ponta a ponta contra um servidor Django real rodando localmente (não mockado) — resultados batem com o esperado. Cenários **4 a 8** exigem um Ollama real com modelo baixado e o daemon do Docker rodando; não foram validados manualmente nesta sessão porque o Docker Desktop não estava ativo no host — cobertos apenas pelos testes automatizados com mocks (`tests/benchmarks/test_executor.py::TestBenchmarkExecutorHardwareProfiles`).
