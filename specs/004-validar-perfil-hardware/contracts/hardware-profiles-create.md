# Contract: Hardware Profiles — Create (atualizado para US-04)

**Endpoint**: `POST /api/v1/hardware-profiles/`
**Feature**: US-04 (extensão do contrato definido em US-01)
**Date**: 2026-06-26

---

## POST /api/v1/hardware-profiles/

Comportamento original (US-01) preservado. US-04 adiciona validação de hardware do host antes de persistir o perfil.

### Request

```json
{
  "name": "2cpu-4gb",
  "vcpus": 2,
  "ram_value": 4,
  "ram_unit": "GB"
}
```

### Response — 201 Created (sem alteração)

```json
{
  "id": 1,
  "name": "2cpu-4gb",
  "vcpus": 2,
  "ram_display": "4 GB",
  "created_at": "2026-06-26T10:00:00Z"
}
```

### Response — 400 Bad Request (novo: excede hardware do host)

Quando `vcpus` ou `ram_mb` excede os recursos disponíveis no host:

```json
{
  "vcpus": ["Excede a capacidade do host. Disponível: 4 vCPUs."]
}
```

```json
{
  "ram_value": ["Excede a RAM utilizável do host. Disponível: 7373 MB (7 GB)."]
}
```

Ambos os campos podem estar presentes simultaneamente se os dois limites forem excedidos.

### Response — 503 Service Unavailable (novo)

Quando o sistema não consegue detectar o hardware do host:

```json
{
  "detail": "Não foi possível detectar o hardware do host. Verifique as permissões do sistema."
}
```

---

## Ordem de validação

1. Validações de formato (US-01): nome, vcpus ≥ 1, ram_value ≥ 1, ram_unit válido
2. Unicidade do nome (US-01)
3. **[US-04]** Detecção de hardware do host → 503 se falhar
4. **[US-04]** Validação contra capacidade do host → 400 se exceder

---

## Log gerado (US-04 — validação de hardware)

Sucesso (dentro dos limites):
```json
{
  "timestamp": "...",
  "level": "INFO",
  "component": "hardware_profiles",
  "operation": "create_profile",
  "profile_name": "2cpu-4gb",
  "requested_vcpus": 2,
  "requested_ram_mb": 4096,
  "host_vcpus": 4,
  "host_ram_usable_mb": 7373,
  "result": "success"
}
```

Falha por excesso de recursos:
```json
{
  "timestamp": "...",
  "level": "WARNING",
  "component": "hardware_profiles",
  "operation": "create_profile",
  "profile_name": "8cpu-32gb",
  "requested_vcpus": 8,
  "requested_ram_mb": 32768,
  "host_vcpus": 4,
  "host_ram_usable_mb": 7373,
  "result": "error",
  "reason": "exceeds_host_capacity"
}
```
