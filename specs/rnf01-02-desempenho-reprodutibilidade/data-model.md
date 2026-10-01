# Data Model: Desempenho do Orquestrador e Reprodutibilidade dos Resultados (RNF-01/RNF-02)

Dois models novos — nenhum model existente é alterado. Ambos seguem padrões já estabelecidos no código (ver research.md).

## `OrchestratorOverheadSample` (app `ollama_metrics`)

Espelha `ResourceUsageSample` (US-15), mas mede o processo orquestrador (host), não o container do modelo.

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID (PK) | `default=uuid.uuid4` |
| `execution_id` | CharField(64), nullable, indexado | Id da `benchmarks.Execution` como **texto, não FK** — mesma convenção de `ResourceUsageSample`/`OllamaMetric`, que evita acoplar `ollama_metrics` ao app `benchmarks` (ajuste feito na implementação, ao ler o model espelhado) |
| `repetition_number` | PositiveIntegerField, nullable | Mesma chave usada por `ResourceUsageSample`/`OllamaMetric` — uma amostra por repetição da célula |
| `peak_ram_mb` | FloatField, nullable | RSS de pico do processo orquestrador durante a célula |
| `avg_cpu_percent` | FloatField, nullable | CPU% médio do processo orquestrador durante a célula (mesma escala 0–100×núcleos do `psutil.Process.cpu_percent`) |
| `sample_count` | IntegerField, default 0 | Nº de amostras coletadas no loop |
| `sampling_interval_ms` | IntegerField | Mesmo intervalo padrão de `DEFAULT_SAMPLE_INTERVAL_SECONDS` (200ms) |
| `created_at` | DateTimeField | `auto_now_add=True` |

**Validação/regra de negócio**: nenhuma nova — campos `None` são aceitos quando a amostragem falha (mesma tolerância de `ResourceUsageSample`, nunca quebra a célula).

**Campos derivados (calculados em leitura, não persistidos)** — ver research.md Decisão 3:
- `cpu_budget_percent` = `avg_cpu_percent / (execution.hardware_profile.vcpus * 100) * 100`
- `ram_budget_percent` = `peak_ram_mb / execution.hardware_profile.ram_mb * 100`
- `threshold_exceeded` = `max(cpu_budget_percent, ram_budget_percent) > ORCHESTRATOR_OVERHEAD_THRESHOLD_PERCENT` (default 5, configurável — FR-004)

**Caso `execution.hardware_profile` seja `None`** (achado U1 do `/speckit-analyze`: `Execution.hardware_profile` é `on_delete=SET_NULL` — um perfil usado num benchmark antigo pode ser excluído depois, US-03, sem apagar a `Execution`): `cpu_budget_percent`, `ram_budget_percent` e `threshold_exceeded` retornam `None`/`null`, nunca uma divisão por perfil ausente. O bloco `orchestrator_overhead` da célula continua expondo `avg_cpu_percent`/`peak_ram_mb` normalmente (esses não dependem do perfil) — só os três campos derivados de orçamento ficam `null`, mesmo padrão "indisponível, não zero/erro" já usado por `resource_metrics` (US-16).

## `RunEnvironmentSnapshot.generation_parameters_snapshot` — cobertura de FR-009/FR-013

Ver a tabela completa do model logo abaixo; este campo merece destaque à parte porque fecha uma lacuna encontrada em `/speckit-analyze` (achado C1): sem ele, duas rodadas do mesmo `BenchmarkConfig` pareceriam sempre ter a mesma configuração-base mesmo que o benchmark tivesse sido editado (`generation_parameters` é uma única linha mutável compartilhada, sem histórico por rodada) entre uma rodada e outra — inviabilizando a checagem de FR-013.

## `RunEnvironmentSnapshot` (app `benchmarks`)

Snapshot imutável das versões de ambiente capturadas no início de uma rodada de execução (`run_number`), reaproveitando o contador de rodadas já existente em `Execution.run_number`/`BenchmarkConfig.current_run_number` (011c).

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID (PK) | `default=uuid.uuid4` |
| `benchmark` | FK → `BenchmarkConfig` | `related_name="environment_snapshots"`; `on_delete=CASCADE` |
| `run_number` | PositiveIntegerField | Mesmo valor de `Execution.run_number` daquela rodada |
| `docker_version` | CharField, nullable | Ex.: `"27.3.1"` |
| `docker_version_determined` | BooleanField, default `True` | `False` quando a captura falhou (FR-008) |
| `ollama_version` | CharField, nullable | Versão reportada por `GET /api/version` do container Ollama do primeiro perfil da rodada |
| `ollama_version_determined` | BooleanField, default `True` | `False` quando a captura falhou (FR-008) |
| `generation_parameters_snapshot` | JSONField | `GenerationParameters.to_dict()` (método já existente) capturado no mesmo instante que as versões acima — base para o gate de configuração-base de FR-009/FR-013 (research.md Decisão 6/7, achado C1 do `/speckit-analyze`) |
| `captured_at` | DateTimeField | `auto_now_add=True` |

**Constraints**: `unique_together = ("benchmark", "run_number")` — uma rodada tem exatamente um snapshot.

**Imutabilidade (FR-006)**: `save()` sobrescrito para recusar update quando `pk` já existe em banco — mesmo padrão de `BenchmarkConfiguration.save()` (bloqueio de "Value Object"). Isso vale também para `generation_parameters_snapshot`: uma vez gravado, nunca reflete edições posteriores ao `GenerationParameters` ao vivo.

**Nota sobre versões de modelo**: já cobertas por `SlmModel.get_exact_version()` (existente, US-05/EP-02) — não duplicadas aqui. A resposta da API/exportação combina `RunEnvironmentSnapshot` (Docker/Ollama) com a lista de `exact_version` dos modelos do benchmark no momento da consulta.

**Nota sobre modelos/perfis/prompts por rodada**: não duplicados neste model — já são recuperáveis por rodada a partir de `Execution.objects.filter(benchmark=..., run_number=X)` (cada `Execution` referencia o `model`/`hardware_profile`/`prompt` efetivamente usado naquela célula). O gate de configuração-base (FR-009/FR-013) usa essa consulta em conjunto com `generation_parameters_snapshot` — ver research.md Decisão 7.

## Relações (resumo)

```text
BenchmarkConfig (existente)
 ├── executions: Execution[] (existente; já tem run_number)
 │     ┄ OrchestratorOverheadSample[]  (NOVO; ligado por execution_id texto, sem FK)
 └── environment_snapshots: RunEnvironmentSnapshot[]  (NOVO, 1 por run_number)
```

## Migração

Duas migrations Django novas (`ollama_metrics` e `benchmarks`), sem alteração de schema em models existentes — sem risco de quebrar dados já persistidos.
