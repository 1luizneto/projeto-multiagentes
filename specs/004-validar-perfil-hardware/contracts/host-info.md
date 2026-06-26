# Contract: Host Info

**Endpoint**: `GET /api/v1/hardware-profiles/host-info/`
**Feature**: US-04
**Date**: 2026-06-26

---

## GET /api/v1/hardware-profiles/host-info/

Retorna os recursos de hardware detectados no host e a margem de reserva aplicada.

### Request

Sem corpo. Sem parâmetros.

### Response — 200 OK

```json
{
  "vcpus": 4,
  "ram_total_mb": 8192,
  "ram_reserve_mb": 819,
  "ram_usable_mb": 7373
}
```

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `vcpus` | int | vCPUs lógicas do host |
| `ram_total_mb` | int | RAM total do host em MB |
| `ram_reserve_mb` | int | Margem reservada para o SO em MB |
| `ram_usable_mb` | int | RAM disponível para perfis (total − reserva) |

### Response — 503 Service Unavailable

Quando o sistema não consegue detectar o hardware do host.

```json
{
  "detail": "Não foi possível detectar o hardware do host. Verifique as permissões do sistema."
}
```

---

## Regra de Cálculo da Reserva

```
ram_reserve_mb = max(int(ram_total_mb * 0.10), 512)
ram_usable_mb  = ram_total_mb - ram_reserve_mb
```

Os valores `0.10` e `512` são constantes nomeadas no código (`OS_RESERVE_PERCENT` e `OS_RESERVE_MIN_MB`), alteráveis pela equipe sem modificar a lógica de validação.

---

## Log gerado

```json
{
  "timestamp": "2026-06-26T10:00:00Z",
  "level": "INFO",
  "component": "hardware_profiles",
  "operation": "get_host_info",
  "vcpus": 4,
  "ram_total_mb": 8192,
  "ram_usable_mb": 7373,
  "result": "success"
}
```

Em caso de falha na detecção:

```json
{
  "timestamp": "2026-06-26T10:00:00Z",
  "level": "ERROR",
  "component": "hardware_profiles",
  "operation": "get_host_info",
  "result": "error",
  "reason": "Descrição do erro de detecção"
}
```
