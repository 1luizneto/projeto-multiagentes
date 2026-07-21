# Implementation Plan: Edição de Perfil de Hardware

**Branch**: `feature-US2-Editar_Perfil_de_Hardware` | **Date**: 2026-06-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-editar-perfil-hardware/spec.md`

## Summary

Adicionar suporte a PUT e PATCH no endpoint de perfis de hardware existente. A lógica de validação de hardware do host (US-04) é reutilizada integralmente. Os dois pontos críticos são: (1) o serializer precisa excluir o próprio perfil na validação de unicidade de nome, e (2) o método `update` precisa converter `ram_value`/`ram_unit` → `ram_mb` da mesma forma que o `create`.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: Django 6.x, Django REST Framework 3.16 — `generics.RetrieveUpdateAPIView` para o novo endpoint de detalhe

**Storage**: SQLite (dev) — tabela `hardware_profiles_hardwareprofile` existente, sem alteração de schema

**Testing**: pytest + pytest-django — novos testes em `Backend/tests/hardware_profiles/`

**Target Platform**: Backend Django local (mesmo ambiente das demais US)

**Project Type**: Web service REST (backend Django)

**Performance Goals**: Validação de hardware em < 1 segundo (mesmo critério da US-04)

**Constraints**: Sem alteração de schema; sem novas dependências externas; sem APIs externas

**Scale/Scope**: Endpoint individual por perfil (`/api/v1/hardware-profiles/<pk>/`)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa; `psutil` lê hardware local |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Novos testes de serializer e view são obrigatórios |
| III. Logging Estruturado | ✅ PASS | Log JSON para `update_profile` com campos antes/depois |
| IV. Simulação Reproduzível | ✅ N/A | Não envolve Docker/cgroups nesta US |
| V. Separação Backend/Frontend | ✅ PASS | Apenas endpoint REST; sem lógica no frontend |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Reutiliza service e lógica de validação existentes; adição mínima |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/002-editar-perfil-hardware/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── hardware-profiles-update.md   ← Phase 1
└── tasks.md             ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Backend/
├── hardware_profiles/
│   ├── models.py              # sem alteração
│   ├── serializers.py         # fix: validate_name exclui self; novo método update()
│   ├── views.py               # novo: HardwareProfileRetrieveUpdateView
│   └── urls.py                # novo padrão: <pk>/
└── tests/
    └── hardware_profiles/
        ├── test_models.py         # sem alteração
        ├── test_serializers.py    # novos casos: update/PATCH + unicidade com self
        ├── test_services.py       # sem alteração
        └── test_views.py          # novos casos: PUT, PATCH, 404, validações
```

**Structure Decision**: Todo o trabalho fica dentro do app Django `hardware_profiles` existente. Nenhum novo app ou módulo é criado.

## Complexity Tracking

> Sem violações na Constitution Check — seção não aplicável.
