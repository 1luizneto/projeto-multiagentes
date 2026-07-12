# Research: Criar Perfil de Hardware (US-01)

**Feature**: `specs/001-criar-perfil-hardware/`
**Date**: 2026-06-25

## Decisão 1 — Estrutura de Apps Django

**Decision**: Um app Django por épico (`hardware_profiles` para EP-01).

**Rationale**: O backlog tem 6 épicos com responsabilidades bem distintas (perfis,
configuração de benchmark, execução, métricas, análise, frontend). Apps separados
evitam que `models.py` e `views.py` cresçam indefinidamente e permitem que diferentes
membros da equipe trabalhem em épicos sem conflitos de merge.

**Alternatives considered**:
- App único `core` — rejeitado: ficaria inchado com 26 US ao longo do projeto.
- Apps por camada (`models/`, `services/`) — rejeitado: não segue convenção Django e
  dificulta `INSTALLED_APPS` e migrações.

---

## Decisão 2 — Input de RAM: campos separados vs. string

**Decision**: Dois campos separados no request: `ram_value` (inteiro) + `ram_unit`
("MB" | "GB").

**Rationale**: Campos separados eliminam ambiguidade no parsing (ex: "4gb" vs "4 GB"
vs "4096") e simplificam validação no serializer: cada campo tem seu próprio
`validate_` method. O armazenamento interno é sempre em MB (`ram_mb`).

**Alternatives considered**:
- String única "4 GB" — rejeitado: parsing frágil, regex de validação complexa.
- Sempre em MB — rejeitado: usuário teria que calcular 1024 para 1 GB, reduz UX.

---

## Decisão 3 — Validação de unicidade case-insensitive

**Decision**: FR-005 restringe nomes a letras minúsculas, números e hífens. Com essa
restrição, `unique=True` padrão no campo `name` é suficiente — não é possível criar
"2CPU-1GB" pois seria rejeitado pela validação de formato antes de verificar unicidade.

**Rationale**: Simplifica o schema do banco (sem necessidade de `UniqueConstraint` com
`Lower()`) mantendo a garantia de unicidade.

**Alternatives considered**:
- `UniqueConstraint(Lower('name'))` — considerado, mas desnecessário dado FR-005.

---

## Decisão 4 — Logging estruturado

**Decision**: Usar `python-json-logger` (biblioteca leve) com handler configurado em
`settings.py`. Logger nomeado `hardware_profiles` emite eventos JSON com campos
`timestamp`, `level`, `component`, `operation`, `profile_name`, `result`.

**Rationale**: `python-json-logger` integra com o sistema de logging padrão do Python
(sem reinventar handlers). Configuração central em `settings.py` mantém consistência
com futuros apps que precisarão do mesmo padrão (princípio III da constituição).

**Alternatives considered**:
- `structlog` — mais poderoso, mas adiciona dependência pesada para o escopo atual.
- Formatter manual — mais controle, mas mais código para manter.

---

## Decisão 5 — API versioning

**Decision**: Prefixo `/api/v1/` nos URLs desde o início.

**Rationale**: O frontend (Sprint 5) consumirá a mesma API. Versionamento desde o
início evita refatoração de URLs quando o frontend for integrado e permite evolução
sem quebrar clientes existentes.

**Alternatives considered**:
- Sem versionamento — rejeitado: dívida técnica garantida quando houver mudanças de contrato.

---

## Decisão 6 — Ordering padrão da listagem

**Decision**: `Meta.ordering = ['name']` no model — ordenação alfabética como padrão
do banco, sem custo adicional na view.

**Rationale**: FR-007 exige ordenação alfabética. Definir no model garante que qualquer
queryset (admin, API, testes) siga a mesma ordem sem depender de `.order_by()` em
cada chamada.

---

## Dependências a instalar

```
pytest
pytest-django
python-json-logger
```

Adicionar ao `Backend/requirements.txt` (criar se não existir).
