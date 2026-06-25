# Implementation Plan: Criar Perfil de Hardware (US-01)

**Branch**: `feature-US1-Criar_Perfil_de_Hardware` | **Date**: 2026-06-25 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-criar-perfil-hardware/spec.md`

## Summary

Implementação do gerenciamento básico de perfis de hardware (EP-01/US-01 e US-01/US-02)
no backend Django. Cria o app `hardware_profiles` com model, serializer DRF, dois
endpoints REST (create + list) e management command de seeding idempotente para os
6 perfis-base do projeto.

## Technical Context

**Language/Version**: Python 3.11+, Django 6.0.6

**Primary Dependencies**: Django 6.0.6, djangorestframework (já instalado), pytest-django (a instalar)

**Storage**: SQLite — `Backend/db.sqlite3` (desenvolvimento)

**Testing**: pytest + pytest-django; cobertura obrigatória de model, serializer e views

**Target Platform**: Local (Windows/Linux); servidor de desenvolvimento Django

**Project Type**: web-service (Django REST API)

**Performance Goals**: criação e listagem em < 2 s (SC-001); escala pequena (~10–100 perfis)

**Constraints**: 100% local — sem APIs externas; logging estruturado JSON obrigatório (FR-008)

**Scale/Scope**: Ferramenta de pesquisa — dezenas de perfis no máximo; operação local single-user

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Justificativa |
|-----------|--------|---------------|
| I. Localidade Total dos Dados | ✅ PASS | SQLite local; nenhuma chamada externa |
| II. Testes Obrigatórios no Core | ✅ PASS | test_models, test_serializers, test_views obrigatórios |
| III. Logging Estruturado | ✅ PASS | FR-008 exige log JSON de cada create (sucesso e falha) |
| IV. Simulação Reproduzível | ✅ N/A | Perfis são dados de configuração; Docker/cgroups fora do escopo desta US |
| V. Separação Backend/Frontend | ✅ PASS | API REST pura; nenhum template HTML |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | 1 model, 1 app, 2 endpoints; sem abstrações desnecessárias |

**→ Todos os gates passam. Prosseguir para Phase 0.**

*Re-check pós-design: ver seção Complexity Tracking — sem violações identificadas.*

## Project Structure

### Documentation (this feature)

```text
specs/001-criar-perfil-hardware/
├── plan.md              # Este arquivo
├── research.md          # Decisões técnicas e justificativas
├── data-model.md        # Modelo de dados e validações
├── quickstart.md        # Guia de validação end-to-end
├── contracts/
│   └── hardware-profiles.md   # Contrato REST da API
└── tasks.md             # Gerado por /speckit-tasks
```

### Source Code (repository root)

```text
Backend/
├── config/
│   ├── settings.py          # Adicionar 'hardware_profiles' em INSTALLED_APPS + logging config
│   └── urls.py              # Incluir hardware_profiles.urls em /api/v1/
├── hardware_profiles/       # Novo app Django (EP-01)
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py            # HardwareProfile model
│   ├── serializers.py       # DRF serializer (create + list)
│   ├── views.py             # HardwareProfileViewSet (list + create)
│   ├── urls.py              # Router DRF
│   ├── admin.py             # Registro no Django Admin
│   └── migrations/
│       └── 0001_initial.py
│   └── management/
│       └── commands/
│           └── seed_hardware_profiles.py
└── tests/
    └── hardware_profiles/
        ├── __init__.py
        ├── test_models.py       # Testes de model e validadores
        ├── test_serializers.py  # Testes de serialização e validação de input
        └── test_views.py        # Testes de integração dos endpoints REST
```

**Structure Decision**: App dedicado `hardware_profiles` por épico (EP-01). Cada épico
futuro (EP-02 benchmark_configs, EP-03 executions, etc.) seguirá o mesmo padrão —
um app Django por épico. Testes em `Backend/tests/` separados dos apps para facilitar
execução isolada da suíte completa.

## Complexity Tracking

> Sem violações de constituição identificadas. Seção vazia por design.
