# Implementation Plan: Validação de Perfil contra Hardware Real

**Branch**: `feature-US4-Validar_Perfil_Hardware` | **Date**: 2026-06-26 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-validar-perfil-hardware/spec.md`

## Summary

Adicionar validação do hardware real do host ao processo de criação de perfis de hardware (US-01). Ao criar um perfil, o sistema lê os recursos do host via `psutil`, aplica uma margem de reserva de SO (10% ou 512 MB, o que for maior, definida como constante nomeada), e rejeita perfis que excedam a capacidade disponível com HTTP 400. Um novo endpoint `GET /api/v1/hardware-profiles/host-info/` expõe os valores detectados. Falha na detecção retorna HTTP 503 (fail-closed). Toda a implementação fica dentro do app `hardware_profiles` existente, sem novo app.

## Technical Context

**Language/Version**: Python 3.14.0 / Django 6.0.6 / Django REST Framework 3.16.0

**Primary Dependencies**: `psutil` (nova — detecção de hardware), `djangorestframework`, `pytest-django`, `unittest.mock` (mock de psutil nos testes)

**Storage**: SQLite (dev) — sem alteração de schema; `HostHardware` não é persistida

**Testing**: pytest 8.4.0 + pytest-django 4.11.1; psutil mockado nos testes para determinismo

**Target Platform**: Windows/Linux host local (desenvolvimento e simulação edge)

**Project Type**: Web service (Django REST API)

**Performance Goals**: Detecção de hardware em < 1 segundo (SC-004)

**Constraints**: Sem chamadas externas; dados 100% locais (Princípio I da constituição)

**Scale/Scope**: Endpoint de baixa frequência — chamado apenas na criação de perfis e na consulta de host-info

## Constitution Check

| Princípio | Gate | Status |
|-----------|------|--------|
| I. Localidade Total dos Dados | psutil lê recursos locais do host; zero chamadas externas | ✅ PASS |
| II. Testes Obrigatórios no Core | Detecção mockada; testes de serviço, serializer e views obrigatórios | ✅ PASS |
| III. Logging Estruturado | FR-009/FR-010: log JSON em cada validação (sucesso, excesso, erro de detecção) | ✅ PASS |
| IV. Simulação Reproduzível | Validação impede perfis impossíveis de simular via Docker/cgroups | ✅ PASS |
| V. Separação Backend/Frontend | Apenas API REST; sem lógica no frontend | ✅ PASS |
| VI. Simplicidade e Entrega Incremental | App existente estendido; constante nomeada para flexibilidade futura | ✅ PASS |

## Project Structure

### Documentation (this feature)

```text
specs/004-validar-perfil-hardware/
├── plan.md                          ← este arquivo
├── research.md                      ← 7 decisões técnicas
├── data-model.md                    ← HostHardware + fluxo de validação
├── quickstart.md                    ← 6 cenários de validação manual
├── contracts/
│   ├── host-info.md                 ← GET /api/v1/hardware-profiles/host-info/
│   └── hardware-profiles-create.md  ← POST atualizado com validação de hardware
└── tasks.md                         ← gerado por /speckit-tasks
```

### Source Code

```text
Backend/
├── requirements.txt                        ← MODIFIED: adicionar psutil
├── hardware_profiles/
│   ├── services.py                         ← NEW: get_host_hardware(), OS_RESERVE_PERCENT, OS_RESERVE_MIN_MB
│   ├── serializers.py                      ← MODIFIED: add HostHardwareSerializer
│   ├── views.py                            ← MODIFIED: add HostInfoView; validação em perform_create
│   └── urls.py                             ← MODIFIED: add path("host-info/", HostInfoView)
└── tests/
    └── hardware_profiles/
        ├── test_services.py                ← NEW: testes de get_host_hardware() e cálculo de reserva
        └── test_views.py                   ← MODIFIED: add testes de host-info e create com validação
```

### Key Technical Decisions

| # | Decisão | Escolha |
|---|---------|---------|
| 1 | Detecção de hardware | `psutil` — `cpu_count()` + `virtual_memory().total` |
| 2 | Localização da lógica | `hardware_profiles/services.py` (app existente, sem novo app) |
| 3 | Constantes de reserva | `OS_RESERVE_PERCENT = 0.10`, `OS_RESERVE_MIN_MB = 512` no topo de `services.py` |
| 4 | URL do endpoint | `GET /api/v1/hardware-profiles/host-info/` |
| 5 | Testes | `unittest.mock.patch` em `psutil.cpu_count` e `psutil.virtual_memory` |
| 6 | Serializer host info | `HostHardwareSerializer` read-only: `vcpus`, `ram_total_mb`, `ram_reserve_mb`, `ram_usable_mb` |
| 7 | Falha de detecção | HTTP 503 via `rest_framework.exceptions.ServiceUnavailable` |

## Complexity Tracking

Nenhuma violação à constituição. Sem entradas.
