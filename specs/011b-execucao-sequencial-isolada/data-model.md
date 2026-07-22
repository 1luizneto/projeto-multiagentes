# Phase 1 Data Model: Garantir Execução Sequencial e Isolada

Esta US **não introduz nenhuma entidade nova nem altera schema existente**. O comportamento de sequencialidade que ela formaliza já é garantido pelo fluxo de controle de `BenchmarkExecutor` (US-10), não por dados persistidos.

## Entidades existentes consultadas (sem alteração)

- **BenchmarkConfig**, **Execution**, **HardwareProfile** (todas da US-10/US-01) — lidas normalmente durante `execute_all`, sem mudança de campos ou relacionamentos.

## Sem novo modelo de "ciclo de vida de container"

Considerou-se (ver `research.md`, Decisão 2) persistir o ciclo de vida de containers num modelo novo, mas isso foi rejeitado — a auditoria de início/fim de container é feita via log estruturado (`container_id` correlacionável), não via tabela no banco. Não há, portanto, migration nem novo modelo Django associado a esta US.
