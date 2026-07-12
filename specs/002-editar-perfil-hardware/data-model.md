# Data Model: Edição de Perfil de Hardware

## Entidades

### HardwareProfile (existente — sem alteração de schema)

| Campo | Tipo | Restrições | Observação |
|-------|------|-----------|------------|
| `id` | inteiro | PK, auto | Imutável |
| `name` | string (max 100) | único, slug (a-z0-9-) | Editável; validação de formato e unicidade reaplicada |
| `vcpus` | inteiro positivo | ≥ 1 | Editável; validação contra host reaplicada |
| `ram_mb` | inteiro positivo | ≥ 1 | Armazenado em MB; editável via `ram_value`+`ram_unit` na API |
| `created_at` | datetime | auto_now_add | Imutável |

### Campos de API (write-only, não persistidos diretamente)

| Campo API | Tipo | Restrições | Mapeamento |
|-----------|------|-----------|------------|
| `ram_value` | inteiro positivo | ≥ 1 | Convertido para `ram_mb` junto com `ram_unit` |
| `ram_unit` | enum | "MB" ou "GB" | Usado na conversão: MB → 1×, GB → 1024× |

## Regras de Validação (reaplicadas no update)

1. **Formato de nome**: `^[a-z0-9][a-z0-9-]*[a-z0-9]$|^[a-z0-9]$`
2. **Unicidade de nome**: sem outro perfil com o mesmo nome (excluindo o próprio perfil sendo editado)
3. **vCPUs**: inteiro ≥ 1 e ≤ vCPUs totais do host
4. **RAM**: `ram_value` ≥ 1 e `ram_mb` resultante ≤ RAM utilizável do host (total − reserva de SO)
5. **Reserva de SO**: `max(ram_total × 10%, 512 MB)` — constante definida em `services.py`

## Sem Alteração de Schema

Nenhuma migration é necessária. A US-02 não adiciona, remove nem modifica campos do model `HardwareProfile`.
