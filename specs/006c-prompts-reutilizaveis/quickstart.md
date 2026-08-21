# Quickstart: Validação de Prompts Reutilizáveis

## Pré-requisitos

- Django server ativo (`python manage.py runserver`) — sem dependência de Docker/Ollama, é uma mudança de dados/API.
- Migrations `0008`/`0009` aplicadas (`python manage.py migrate`) — a migration de dados (backfill) precisa já ter rodado pra validar o Cenário 6.
- Um modelo (`SlmModel`) e um perfil de hardware (`HardwareProfile`) já cadastrados, pra poder criar benchmarks nos cenários abaixo.

## Cenários de Validação

### 1. Criar um prompt na biblioteca

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/prompts/ \
  -H "Content-Type: application/json" \
  -d '{"label": "q1", "text": "Qual a capital da França?", "expected_response": "Paris", "type": "TEXT"}'
```

**Resultado esperado**: `201 Created`, prompt retornado com `id`.

---

### 2. Reaproveitar esse prompt na criação de um benchmark

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "bench-reuso",
    "number_of_executions": 5,
    "slm_models": ["<uuid-modelo>"],
    "hardware_profiles": [<id-perfil>],
    "generation_parameters": {"temperature": 0.0},
    "prompts": [{"id": "<uuid-do-prompt-do-cenario-1>"}]
  }'
```

**Resultado esperado**: `201 Created`; o `prompts` retornado mostra uma cópia com o mesmo `text`/`expected_response` do prompt da biblioteca, mas um `id` diferente do original.

---

### 3. Editar o prompt na biblioteca e confirmar que o benchmark não muda

```bash
curl -X PATCH http://localhost:8000/api/v1/benchmarks/prompts/<uuid-do-prompt-do-cenario-1>/ \
  -H "Content-Type: application/json" \
  -d '{"text": "Qual é a capital da França, na Europa?"}'

curl http://localhost:8000/api/v1/benchmarks/benchmarks/<id-do-bench-reuso>/
```

**Resultado esperado**: a edição do cenário 1 retorna `200 OK`; ao consultar o benchmark do cenário 2, o `text` do prompt associado continua "Qual a capital da França?" — **não** reflete a edição.

---

### 4. Excluir o prompt da biblioteca e confirmar que o benchmark continua funcionando

```bash
curl -X DELETE http://localhost:8000/api/v1/benchmarks/prompts/<uuid-do-prompt-do-cenario-1>/

curl http://localhost:8000/api/v1/benchmarks/benchmarks/<id-do-bench-reuso>/
```

**Resultado esperado**: `204 No Content` na exclusão; o benchmark continua respondendo normalmente, com sua cópia do prompt intacta.

---

### 5. Criar um benchmark com prompt novo digitado na hora, e confirmar que ele vira biblioteca

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "bench-prompt-inline",
    "number_of_executions": 5,
    "slm_models": ["<uuid-modelo>"],
    "hardware_profiles": [<id-perfil>],
    "generation_parameters": {"temperature": 0.0},
    "prompts": [{"label": "inline1", "text": "Prompt criado na hora", "type": "TEXT"}]
  }'

curl http://localhost:8000/api/v1/benchmarks/prompts/
```

**Resultado esperado**: o benchmark é criado normalmente; `GET /prompts/` passa a incluir uma entrada com `label="inline1"` — o prompt digitado na hora também está disponível na biblioteca pra reuso futuro (FR-008).

---

### 6. Confirmar que prompts pré-existentes (antes da migração) estão na biblioteca

```bash
curl http://localhost:8000/api/v1/benchmarks/prompts/
```

**Resultado esperado**: todo prompt que já existia antes desta mudança (associado a um benchmark anterior) aparece na listagem — resultado do backfill da migration `0009` (SC-004).

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/test_prompt_library.py tests/benchmarks/test_api.py tests/benchmarks/test_core_services.py -v
```

Cobre, sem depender de Docker/Ollama:

- `clone_for_benchmark` cria uma cópia independente (textual e multimodal), com `source_prompt` apontando pro original.
- Editar/excluir um prompt da biblioteca nunca afeta cópias já feitas (US3) — inclusive quando o prompt tem múltiplas cópias em benchmarks diferentes.
- `unique_together` continua valendo só entre cópias do mesmo benchmark; rótulos repetidos na biblioteca não geram erro.
- `PromptViewSet` nunca lista/edita/exclui uma cópia — só entradas de biblioteca.
- `BenchmarkSerializer.create()` aceita `{"id": ...}` (reuso) e o formato antigo (criação inline) lado a lado no mesmo payload.
- `ConfigurationImporter` também persiste os prompts importados na biblioteca.
- Migration de dados (`0009`): 1 entrada de biblioteca criada por cópia pré-existente, `source_prompt` da cópia setado corretamente, nenhuma linha original alterada/removida.
