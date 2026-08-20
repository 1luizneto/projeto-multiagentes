# Research: Número Ímpar de Execuções por Benchmark

Nenhum item ficou marcado `NEEDS CLARIFICATION` no Technical Context — as duas questões técnicas levantadas durante o preenchimento foram resolvidas por inspeção direta do código existente (não exigiram pesquisa externa). Documentadas abaixo pelo formato Decision/Rationale/Alternatives por padronização com o template.

## 1. Onde implementar a validação (ímpar e ≥ 5)

**Decision**: Método `validate_number_of_executions(self, value)` em `BenchmarkSerializer` (`Backend/benchmarks/serializers/benchmark_serializer.py`), seguindo o mesmo padrão já usado por `validate_slm_models` e `validate_hardware_profiles` no mesmo arquivo.

**Rationale**: Já decidido e confirmado com o usuário durante `/speckit-clarify` (ver spec.md, FR-007): a regra deve valer só na entrada via API, não como constraint de persistência em `BenchmarkConfig.clean()`. Um `validate_<campo>` de serializer roda antes de qualquer `.save()`, produz erro DRF padrão (400 + corpo `{"number_of_executions": [...]}`) e não é herdado por nenhum outro caminho de criação (ORM direto em testes, `ConfigurationImporter`), satisfazendo FR-008 automaticamente sem código extra.

**Alternatives considered**:
- *`BenchmarkConfig.clean()`* — rejeitada: roda em todo `.save()`, inclusive updates de registros antigos e fixtures internas de teste que usam valores incidentais (1, 2, 10); quebraria ~20 testes não relacionados e tornaria benchmarks antigos não-atualizáveis (violaria FR-004/US2).
- *Validator a nível de campo do model (`validators=[...]` no `IntegerField`)* — rejeitada pelo mesmo motivo: validators de campo do model também rodam em `full_clean()`/`save()`, mesmo problema do `clean()`.

## 2. Mudança do `default` do campo (20 → ímpar ≥ 5) exige migration?

**Decision**: Sim — gerar uma migration `AlterField` trivial (sem alteração de schema/dado, só do valor default declarado no model), via `python manage.py makemigrations`.

**Rationale**: O projeto já trata mudanças de `default` de campo como parte do estado versionado do model (ver `0006_benchmarkconfig_timeout_seconds.py`, que registra o `default=120` na migration). Embora SQLite/PostgreSQL não precisem reescrever linhas existentes (o default só é aplicado pelo Django em novos INSERTs que omitem o campo), deixar de gerar a migration causaria `makemigrations --check`/`manage.py check` acusando estado de model divergente do histórico de migrations.

**Alternatives considered**: Deixar sem migration — rejeitada, gera drift entre `models.py` e o histórico de migrations, sinalizado por qualquer verificação de CI que rode `makemigrations --check --dry-run`.

## 3. Valor exato do novo default

**Decision**: `21` (ímpar, ≥ 5, mais próximo do valor atual de 20 — minimiza a mudança de comportamento pra quem depende do default atual).

**Rationale**: Spec (Assumptions) só exige "ímpar ≥ 5"; `21` é a escolha que menos surpreende quem já espera algo perto de 20 repetições por célula, mantendo o espírito original da US-07 (que recomendava default ≥ 20).

**Alternatives considered**: `5` (mínimo absoluto) — rejeitado por reduzir drasticamente o rigor estatístico padrão sem necessidade, já que a spec não pede o menor valor possível como default.
