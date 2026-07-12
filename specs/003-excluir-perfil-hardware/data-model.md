# Phase 1 Data Model: Exclusão de Perfil de Hardware

Nenhuma alteração de schema é introduzida por esta US. A entidade abaixo já existe desde a US-01 e é reutilizada sem mudanças de estrutura.

## HardwareProfile (existente, sem alteração de schema)

| Campo | Tipo | Regras |
|---|---|---|
| `id` | inteiro (PK, auto) | Identificador único usado para localizar o perfil a excluir |
| `name` | string (único, slug) | Sem alteração nesta US |
| `vcpus` | inteiro positivo | Sem alteração nesta US |
| `ram_mb` | inteiro positivo | Sem alteração nesta US |
| `created_at` | datetime (auto) | Sem alteração nesta US |

**Transição de estado relevante a esta US**: `existente → removido`. Não há estado intermediário (soft delete) — a remoção é direta (`DELETE FROM hardware_profiles_hardwareprofile WHERE id = <pk>`), disparada apenas quando `confirm=true` é validado pela view. Não há campo de "confirmação" persistido — o parâmetro `confirm` existe somente na requisição HTTP, não no modelo de dados.

**Relacionamentos**: `execucao_benchmark.ExecutionLog.profile` (FK reversa, `related_name="execution_logs"`) — ver entidade abaixo e `research.md` (Decisão 3).

## ExecutionLog (app `execucao_benchmark`, alteração de schema nesta US)

| Campo | Tipo (atual) | Tipo (após esta US) | Regras |
|---|---|---|---|
| `profile` | FK → `HardwareProfile`, `on_delete=CASCADE`, não-nulo | FK → `HardwareProfile`, `on_delete=SET_NULL`, **`null=True`** | Alterado nesta US via migration. Ao excluir o `HardwareProfile` referenciado, este campo passa a `NULL` em vez de apagar a linha. |
| demais campos (`image`, `container_id`, `exit_code`, `oom_killed`, `cgroup_memory_limit_bytes`, `duration_seconds`, `logs`, `created_at`) | — | sem alteração | Preservados integralmente quando o perfil referenciado é excluído. |

**Transição de estado relevante a esta US**: quando um `HardwareProfile` referenciado por um ou mais `ExecutionLog` é excluído, cada `ExecutionLog.profile` transita de `<perfil>` → `NULL`. A linha do `ExecutionLog` em si nunca é removida por essa exclusão (requisito FR-006).

**Migration necessária**: `Backend/execucao_benchmark/migrations/000X_alter_executionlog_profile_set_null.py` — `AlterField` em `profile` (`on_delete=SET_NULL`, `null=True`). Não há dado existente a migrar (campo passa de não-nulo para nulável; nenhuma linha precisa de backfill).
