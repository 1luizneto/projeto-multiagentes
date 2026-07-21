# Implementation Plan: Exclusão de Perfil de Hardware

**Branch**: `feature-US3-Excluir_Perfil_de_Hardware` | **Date**: 2026-07-08 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-excluir-perfil-hardware/spec.md`

## Summary

Adicionar suporte a DELETE no endpoint de detalhe de perfil de hardware já existente (`HardwareProfileRetrieveUpdateView`, que passa a também suportar destroy). A exclusão só é efetivada se a requisição incluir o query param `confirm=true`; caso contrário retorna 400 com mensagem clara, sem tocar no banco. **Correção de escopo (achado durante `/speckit-tasks`)**: `execucao_benchmark.ExecutionLog.profile` é uma FK real para `HardwareProfile` com `on_delete=CASCADE` — apagaria os logs de execução junto com o perfil, violando FR-006. Esta US também muda essa FK para `on_delete=SET_NULL` (com migration no app `execucao_benchmark`), decisão validada com o usuário (ver `research.md`, Decisão 3).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: Django 6.x, Django REST Framework 3.16 — `generics.RetrieveUpdateDestroyAPIView` substituindo o atual `RetrieveUpdateAPIView`

**Storage**: SQLite (dev) — tabela `hardware_profiles_hardwareprofile` sem alteração de schema; tabela `execucao_benchmark_executionlog` recebe 1 migration (`profile` passa a `null=True`, `on_delete=SET_NULL`)

**Testing**: pytest + pytest-django — novos testes em `Backend/tests/hardware_profiles/test_views.py`

**Target Platform**: Backend Django local (mesmo ambiente das demais US)

**Project Type**: Web service REST (backend Django)

**Performance Goals**: N/A — operação de exclusão simples, sem validação de hardware do host envolvida

**Constraints**: Sem novas dependências externas; migration em `execucao_benchmark` limitada a `AlterField` (sem backfill de dados, ver `data-model.md`)

**Scale/Scope**: Endpoint individual por perfil (`DELETE /api/v1/hardware-profiles/<pk>/?confirm=true`)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa; exclusão é operação local no ORM |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Novos testes de view cobrindo confirmação, sucesso e 404 são obrigatórios |
| III. Logging Estruturado | ✅ PASS | Log JSON para `delete_profile` com id, nome, confirmação e resultado |
| IV. Simulação Reproduzível | ✅ N/A | Não envolve Docker/cgroups nesta US |
| V. Separação Backend/Frontend | ✅ PASS | Apenas endpoint REST; sem lógica no frontend |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Reutiliza a view de detalhe existente; adição mínima (mixin + override de `destroy`); mudança na FK de `execucao_benchmark` é uma `AlterField` isolada, sem novos campos ou lógica |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/003-excluir-perfil-hardware/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── hardware-profiles-delete.md   ← Phase 1
└── tasks.md             ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Backend/
├── hardware_profiles/
│   ├── models.py              # sem alteração
│   ├── serializers.py         # sem alteração (DELETE não usa serializer de escrita)
│   ├── views.py                # HardwareProfileRetrieveUpdateView → RetrieveUpdateDestroyAPIView + perform_destroy/destroy override
│   └── urls.py                # sem alteração (mesma rota <pk>/ já roteia DELETE)
├── execucao_benchmark/
│   ├── models.py               # ExecutionLog.profile: on_delete=CASCADE → SET_NULL, null=True
│   └── migrations/
│       └── 000X_alter_executionlog_profile_set_null.py   # nova migration
└── tests/
    ├── hardware_profiles/
    │   ├── test_models.py         # sem alteração
    │   ├── test_serializers.py    # sem alteração
    │   ├── test_services.py       # sem alteração
    │   └── test_views.py          # novos casos: DELETE sem confirm (400), DELETE com confirm=true (204), DELETE de perfil inexistente (404), DELETE idempotência (segunda chamada → 404), DELETE preserva ExecutionLog (profile vira NULL)
    └── (execucao_benchmark segue com testes em Backend/execucao_benchmark/tests.py — sem novo teste dedicado nesta US, comportamento coberto do lado de hardware_profiles/test_views.py)
```

**Structure Decision**: A maior parte do trabalho fica dentro do app Django `hardware_profiles` existente, estendendo a mesma view usada pela US-02. Adicionalmente, uma migration pontual em `execucao_benchmark` corrige a estratégia de exclusão da FK para satisfazer FR-006 (achado durante o planejamento de tasks, ver Summary). Nenhum novo app ou dependência é criado.

## Complexity Tracking

> Sem violações na Constitution Check — seção não aplicável.
