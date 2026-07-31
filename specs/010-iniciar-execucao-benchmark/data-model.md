# Phase 1 Data Model: Iniciar Execução de Benchmark

Duas entidades existentes ganham novos campos/relações. Nenhuma entidade nova é criada — a US reutiliza `HardwareProfile` (US-01), `BenchmarkConfig` e `Execution` (ambas de Jeferson/Arthur, app `benchmarks`) sem duplicar estrutura.

## HardwareProfile (app `hardware_profiles`, existente, sem alteração de schema)

| Campo | Tipo | Regras |
|---|---|---|
| `id` | inteiro (PK, auto) | Usado para associar o perfil a um `BenchmarkConfig` e a cada `Execution` |
| `name`, `vcpus`, `ram_mb`, `created_at` | — | Sem alteração nesta US (US-01) |

**Relacionamentos novos nesta US** (definidos do lado de `BenchmarkConfig`/`Execution`, não aqui): `benchmarks` (M2M reversa de `BenchmarkConfig.hardware_profiles`), `executions` (FK reversa de `Execution.hardware_profile`).

## BenchmarkConfig (app `benchmarks`, alteração de schema nesta US)

| Campo | Tipo | Regras |
|---|---|---|
| `hardware_profiles` *(novo)* | `ManyToManyField` → `hardware_profiles.HardwareProfile`, `related_name="benchmarks"` | Mínimo 1, máximo `settings.MAX_HARDWARE_PROFILES_PER_BENCHMARK` (padrão 5) — validado em `ConfigurationValidator.validate_hardware_profiles`, chamado por `validate_full_benchmark` (que já é invocado antes de iniciar a execução). Sem perfil associado, a execução é rejeitada (FR-002). |
| demais campos (`name`, `description`, `number_of_executions`, `slm_models`, `generation_parameters`, `prompts`, `status`, ...) | — | Sem alteração nesta US |

**Transição de estado relevante a esta US**: nenhuma nova — `status` (`DRAFT → READY → RUNNING → COMPLETED/CANCELLED`) já existe e não muda de comportamento; a checagem de perfis passa a fazer parte da validação que hoje já roda em `BenchmarkViewSet.create` e implicitamente antes de `execute_all`.

**Migration necessária**: `benchmarks/migrations/000X_benchmarkconfig_hardware_profiles.py` — cria a tabela M2M intermediária (`benchmarks_benchmarkconfig_hardware_profiles`). Configurações já existentes ficam com a relação vazia (nenhum backfill possível nem necessário — ver spec.md → Assumptions, "benchmarks já existentes... não são migrados automaticamente com um perfil").

## Execution (app `benchmarks`, alteração de schema nesta US)

| Campo | Tipo | Regras |
|---|---|---|
| `hardware_profile` *(novo)* | `ForeignKey` → `hardware_profiles.HardwareProfile`, `on_delete=models.SET_NULL`, `null=True`, `blank=True`, `related_name="executions"` | Preenchido por `BenchmarkExecutor.prepare_executions` para toda `Execution` criada a partir desta US (uma por combinação modelo × perfil × prompt × tentativa). `null=True` existe só para não quebrar `Execution`s históricas criadas antes desta US (sem perfil) — toda `Execution` nova sempre recebe um perfil não-nulo na criação. |
| demais campos (`benchmark`, `model`, `prompt`, `attempt_number`, `generated_response`, `response_time`, `generated_tokens`, `metrics`, `status`, `error`, `detailed_log`, `created_at`) | — | Sem alteração de schema. `status=FAILED` + `error` continuam sendo o mecanismo usado para registrar falha por OOM (sem retry, conforme `/speckit-clarify`) — nenhum novo campo de "motivo de falha" é necessário, `error` já é texto livre. |

**Transição de estado relevante a esta US**: nenhuma mudança no enum `ExecutionStatus` — apenas uma nova causa possível para `FAILED` (OOM imposto pelo perfil), registrada na mensagem de `error`, e um novo dado associado (`hardware_profile`) em todo `Execution` criado por esta US, usado por `generate_results`/consultas de resultado para satisfazer FR-007/SC-003.

**Migration necessária**: `benchmarks/migrations/000X_execution_hardware_profile.py` — `AddField` de `hardware_profile` (nullable). Nenhum backfill de dado — `Execution`s existentes ficam com `hardware_profile=NULL`, consistente com o fato de terem sido criadas antes de perfis existirem no fluxo de execução.

## Novo parâmetro de configuração (não é campo de banco)

| Nome | Local | Valor padrão | Uso |
|---|---|---|---|
| `MAX_HARDWARE_PROFILES_PER_BENCHMARK` | `Backend/config/settings.py` | `5` | Lido por `ConfigurationValidator.validate_hardware_profiles` para rejeitar benchmarks com mais perfis do que o permitido (FR-001, SC-006). Ver `research.md`, Decisão 6. |
