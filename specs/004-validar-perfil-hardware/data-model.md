# Data Model: Validação de Perfil contra Hardware Real

**Feature**: US-04
**Date**: 2026-06-26

---

## Entidades

### HostHardware (não persistida)

Representa os recursos detectados no host no momento da requisição. Não é salva no banco — é calculada a cada chamada.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `vcpus` | int | Número de vCPUs lógicas detectadas no host |
| `ram_total_mb` | int | RAM total do host em MB |
| `ram_reserve_mb` | int | Margem reservada para o SO em MB (calculada: `max(ram_total_mb * 0.10, 512)`) |
| `ram_usable_mb` | int | RAM disponível para perfis em MB (`ram_total_mb - ram_reserve_mb`) |

**Regra de reserva**:
```
ram_reserve_mb = max(int(ram_total_mb * OS_RESERVE_PERCENT), OS_RESERVE_MIN_MB)
ram_usable_mb  = ram_total_mb - ram_reserve_mb
```

Constantes nomeadas (em `services.py`):
- `OS_RESERVE_PERCENT = 0.10`
- `OS_RESERVE_MIN_MB = 512`

**Exemplo** — host com 8192 MB de RAM:
- reserva = max(819, 512) = 819 MB
- utilizável = 8192 − 819 = 7373 MB

**Exemplo** — host com 2048 MB de RAM:
- reserva = max(204, 512) = 512 MB
- utilizável = 2048 − 512 = 1536 MB

---

### HardwareProfile (existente — US-01, sem alteração de schema)

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `id` | int (PK) | Auto-gerado |
| `name` | str (unique) | Slug do perfil |
| `vcpus` | int ≥ 1 | vCPUs solicitadas |
| `ram_mb` | int ≥ 1 | RAM solicitada em MB |
| `created_at` | datetime | Auto-preenchido |

**Validações adicionadas pela US-04** (aplicadas na criação):
- `vcpus ≤ host.vcpus`
- `ram_mb ≤ host.ram_usable_mb`

---

## Fluxo de Validação (criação de perfil)

```
POST /api/v1/hardware-profiles/
         │
         ▼
  Serializer valida formato
  (nome, vcpus ≥ 1, ram ≥ 1)
         │
         ▼
  get_host_hardware()
    ├── falha de detecção → HTTP 503
    └── sucesso → HostHardware
         │
         ▼
  vcpus > host.vcpus?   → HTTP 400 + available_vcpus
  ram_mb > host.ram_usable_mb? → HTTP 400 + available_ram_mb
         │
         ▼
  HardwareProfile.objects.create()
         │
         ▼
  HTTP 201 + perfil criado
```

---

## Campos de Erro (HTTP 400 por excesso de recursos)

Quando a validação de hardware rejeita a criação, a resposta inclui:

```json
{
  "vcpus": ["Excede a capacidade do host. Disponível: 4 vCPUs."],
  "ram_value": ["Excede a RAM utilizável do host. Disponível: 7373 MB (7.2 GB)."]
}
```

Formato consistente com os erros de campo já existentes em US-01.
