# API Contract: Perfis de Hardware na Execução de Benchmark

**Base URL**: `/api/v1/benchmarks/`

Esta US estende endpoints já existentes (`BenchmarkViewSet`, `benchmarks/urls.py`) — nenhuma rota nova é criada.

---

## POST /api/v1/benchmarks/benchmarks/ (estendido)

Cria uma configuração de benchmark. Passa a aceitar `hardware_profiles`, seguindo o mesmo padrão já usado por `slm_models`.

**Request body** (campos novos em negrito, demais campos inalterados — ver serializer existente):

```json
{
  "name": "bench-edge-1",
  "number_of_executions": 20,
  "slm_models": ["<uuid-modelo-1>"],
  "hardware_profiles": ["<id-perfil-1>", "<id-perfil-2>"],
  "generation_parameters": { "...": "..." },
  "prompts": [ { "...": "..." } ]
}
```

**Response 201 Created**: representação do benchmark, incluindo `hardware_profiles` expandido (mesmo padrão de `slm_models` em `to_representation`):

```json
{
  "id": "<uuid>",
  "name": "bench-edge-1",
  "hardware_profiles": [
    { "id": 1, "name": "2cpu-2gb", "vcpus": 2, "ram_mb": 2048 }
  ],
  "...": "..."
}
```

**Response 400 Bad Request** — nenhum perfil informado, ou mais perfis do que o limite configurado (`MAX_HARDWARE_PROFILES_PER_BENCHMARK`, padrão 5):

```json
{ "hardware_profiles": ["O benchmark deve possuir entre 1 e 5 perfis de hardware."] }
```

---

## PATCH /api/v1/benchmarks/benchmarks/{id}/ (estendido)

Mesmas regras de validação de `hardware_profiles` aplicadas na atualização.

---

## POST /api/v1/benchmarks/benchmarks/{id}/executar/ (comportamento estendido)

Inicia a execução. Assinatura da requisição não muda (`{"strategy": "SEQUENTIAL" | "PARALLEL_2" | ...}`, opcional), mas o comportamento muda quando há perfis associados:

- Se `benchmark.hardware_profiles` estiver vazio → **400 Bad Request**, execução não é iniciada:
  ```json
  { "error": "É necessário associar ao menos um perfil de hardware antes de iniciar a execução." }
  ```
- Se `benchmark.hardware_profiles` não estiver vazio → o valor de `strategy` enviado é **ignorado**; a execução roda estritamente sequencial, disparando cada célula (modelo × perfil × prompt × tentativa) contra um container Ollama restrito ao perfil da célula (ver `research.md`, Decisões 1–4).
- Se o Docker não estiver disponível no host no momento da execução → **503 Service Unavailable**:
  ```json
  { "error": "Ambiente de restrição de hardware (Docker) indisponível — não é possível iniciar a execução." }
  ```
- Demais respostas (409 se já em execução, 500 em falha inesperada) seguem inalteradas.

**Response 200 OK** (execução concluída ou interrompida): mesmo formato de `get_progress()` já existente, com `total_executions` agora refletindo M × P × K × N (P = número de perfis).

---

## GET /api/v1/benchmarks/benchmarks/{id}/resultados/ (sem mudança de payload)

Continua retornando apenas estatísticas agregadas (`analytics`: latência, throughput, taxa de sucesso) — não muda nesta US. Não é onde FR-007 é satisfeito.

---

## GET /api/v1/benchmarks/execucoes/ e /{id}/ (representação estendida — é aqui que FR-007 é satisfeito)

`ExecutionSerializer` passa a incluir `hardware_profile_id` + `hardware_profile_name` (mesmo padrão de `model`/`model_name`), para que cada execução individual referencie explicitamente o perfil sob o qual rodou:

```json
{
  "id": "<uuid>",
  "benchmark": "<uuid>",
  "model": "<uuid>",
  "model_name": "llama3:8b",
  "hardware_profile": 1,
  "hardware_profile_name": "2cpu-2gb",
  "prompt": "<uuid>",
  "prompt_label": "p1",
  "attempt_number": 1,
  "status": "FAILED",
  "error": "Execução interrompida por limite de memória (OOM) imposto pelo perfil '2cpu-2gb'.",
  "...": "..."
}
```

---

## Notas

- Nenhum endpoint novo é criado — apenas extensão de payloads de entrada/saída já existentes, consistente com a decisão de reaproveitar o fluxo de execução já implementado (ver `plan.md` → Summary).
- A rejeição por falta de perfil (400) e por Docker indisponível (503) ocorrem **antes** de qualquer célula ser criada/disparada — nenhum estado parcial é deixado no benchmark nesses casos.
