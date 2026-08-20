# Data Model: Número Ímpar de Execuções por Benchmark

Nenhuma entidade nova. Esta feature altera apenas a regra de validação e o valor default de um campo já existente.

## Entidade: `BenchmarkConfig` (`Backend/benchmarks/models/benchmark_config.py`)

| Campo | Tipo atual | Mudança nesta feature |
|---|---|---|
| `number_of_executions` | `IntegerField(default=20)` | `default` muda de `20` → `21` (ímpar, ≥ 5). **Sem mudança de tipo, sem mudança na constraint do model** (`clean()` continua validando só `>= 1` — a regra "ímpar e ≥ 5" não é adicionada aqui, ver Rationale abaixo). |

**Rationale da não-mudança no model**: decidido em `/speckit-clarify` (ver `spec.md`, FR-007) — a regra vale só na entrada via API (camada de serializer), não como constraint de persistência, para não invalidar registros antigos nem quebrar fixtures internas de teste que usam o campo como valor incidental.

## Camada de validação (não é uma entidade, mas é o core desta feature): `BenchmarkSerializer`

Novo método `validate_number_of_executions(self, value)` em `Backend/benchmarks/serializers/benchmark_serializer.py`, seguindo o mesmo padrão de `validate_slm_models`/`validate_hardware_profiles` já existentes na mesma classe.

**Regras** (mapeadas para os FRs da spec):

| Condição de entrada | Resultado | FR |
|---|---|---|
| `value` é par | `ValidationError` — mensagem explicando que deve ser ímpar | FR-001, FR-005 |
| `value` é ímpar mas `< 5` | `ValidationError` — mensagem explicando que o mínimo é 5 | FR-002, FR-005 |
| `value` é ímpar e `>= 5` | Aceito | — |

Roda automaticamente tanto em `create` (POST) quanto em `update`/`partial_update` (PUT/PATCH) sempre que `number_of_executions` está presente no payload recebido — é o comportamento padrão de um `validate_<field>` do DRF, sem código adicional necessário para diferenciar create de update (FR-003). Em um PATCH que **não** inclui `number_of_executions`, o validator não roda para esse campo — um benchmark antigo com valor inválido pode ter outros campos atualizados livremente (FR-004).

## Fluxos que permanecem fora desta validação (por design, ver FR-008)

- `ConfigurationImporter._process_import` (`Backend/benchmarks/services/configuration_importer.py`) — cria `BenchmarkConfig` via `.objects.create(...)` direto, sem passar por `BenchmarkSerializer`. Continua aceitando qualquer `number_of_executions` vindo do arquivo importado (US-09), sem nenhuma mudança de código necessária aqui — a exenção é uma consequência natural de onde a regra foi colocada (item 1 do `research.md`), não algo que precisa ser implementado.
- Qualquer `BenchmarkConfig.objects.create(...)`/`.save()` direto em código interno (fixtures de teste, scripts, admin do Django) — só passa pelo `clean()` do model, que não ganha a regra nova.
