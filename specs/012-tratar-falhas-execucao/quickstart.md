# Quickstart: Validação do Tratamento de Falhas Durante a Execução

## Pré-requisitos

- Mesmos pré-requisitos da US-10 (`specs/010-iniciar-execucao-benchmark/quickstart.md`): Docker rodando, Django server ativo, Ollama com ao menos um modelo baixado, `SlmModel` cadastrado.
- Um benchmark configurado com ao menos 1 perfil de hardware e 2 modelos (US-05), sendo um deles textual e um deles apto a receber um prompt multimodal pulável (US-06b, `can_be_skipped=True`) — necessário apenas para o cenário 2 abaixo.

⚠️ Os cenários de OOM, timeout e falha de carregamento de modelo desta US são difíceis de provocar de ponta a ponta de forma determinística num ambiente real (dependem de travar um modelo de propósito ou esgotar RAM do host) — a validação primária desses três casos é via testes automatizados com mocks (seção final). Os cenários abaixo cobrem o que é razoável validar manualmente contra um servidor real.

## Cenários de Validação

### 1. Rodar um benchmark com uma célula pulável e conferir o status distinto

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/executar/
curl http://localhost:8000/api/v1/benchmarks/execucoes/?benchmark=<id>
```

**Resultado esperado**: a célula que casa um prompt multimodal com o modelo somente-texto (marcado `can_be_skipped=True`) aparece com `status="SKIPPED"` — não mais `status="COMPLETED"` com `metrics.skipped=True` (comportamento anterior).

---

### 2. Consultar o progresso e conferir a contagem separada de puladas

```bash
curl http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/progresso/
```

**Resultado esperado**: payload inclui a chave nova `"skipped"` com a contagem de células puladas, distinta de `"completed"` (ver `data-model.md` para o formato completo). `"failed"` continua agregando falhas genéricas, OOM e (a partir desta US) timeout.

---

### 3. Conferir que uma célula falhada tem motivo identificável por categoria

```bash
curl http://localhost:8000/api/v1/benchmarks/execucoes/?benchmark=<id>&status=FAILED
```

**Resultado esperado**: cada execução com `status="FAILED"` tem um `error` que identifica a categoria — `"(OOM)"` para estouro de memória, `"Falha ao carregar modelo"` para modelo ausente/corrompido no container, ou o texto de erro genérico de inferência para os demais casos (ver tabela em `data-model.md`).

---

### 4. Provocar um timeout de forma controlada (opcional, requer Django shell)

Como o timeout de produção é 120s, provocar isso manualmente contra um Ollama real é lento. Para validar o comportamento sem esperar 120s de verdade, reduza temporariamente a constante `INFERENCE_TIMEOUT_SECONDS` em `benchmark_executor.py` (ou monkeypatch via `python manage.py shell`) para poucos segundos, aponte para um modelo que não existe no container restrito (nunca vai responder no tempo), e rode a execução:

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/executar/
curl http://localhost:8000/api/v1/benchmarks/execucoes/?benchmark=<id>
```

**Resultado esperado**: a célula travada aparece com `status="TIMEOUT"`, não é reexecutada (sem retentativas), e as demais células do mesmo perfil e dos perfis seguintes são processadas normalmente. Verificável via `docker ps`/logs que o container do perfil foi recriado (novo `container_id` nos logs estruturados) antes da próxima célula.

Reverta a constante para 120 antes de commitar.

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/test_executor.py -v
```

Cobre, com mocks do client `ollama`/SDK `docker` (sem depender de travar um modelo real ou esgotar RAM real):

- Timeout sem retry + reinício do container do perfil (espelha o teste já existente de OOM sem retry).
- Status `SKIPPED` para célula pulável (em vez de `COMPLETED`).
- Contagens separadas de `completed`/`skipped`/`failed` em `get_progress`.
- Mensagem de motivo estruturada para falha de carregamento de modelo, distinta de erro de inferência genérico.
- Regressão: os testes já existentes de OOM (`test_oom_failure_has_no_retry_and_restarts_container`) e de execução sequencial (US-11b) continuam passando sem alteração de comportamento.
