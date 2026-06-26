# Data Model: Criar Perfil de Hardware (US-01)

**Feature**: `specs/001-criar-perfil-hardware/`
**Date**: 2026-06-25

## Entidade: HardwareProfile

**App Django**: `hardware_profiles`
**Tabela**: `hardware_profiles_hardwareprofile`

### Campos

| Campo | Tipo Django | Tipo DB | Restrições | Descrição |
|-------|-------------|---------|------------|-----------|
| `id` | `AutoField` | INTEGER PK | auto | Chave primária gerada automaticamente |
| `name` | `CharField(max_length=100)` | VARCHAR(100) | `unique=True`, `NOT NULL` | Slug único do perfil (ex: "2cpu-4gb") |
| `vcpus` | `PositiveIntegerField` | INTEGER | `NOT NULL`, `>= 1` | Número de vCPUs simuladas |
| `ram_mb` | `PositiveIntegerField` | INTEGER | `NOT NULL`, `>= 1` | RAM armazenada em MB |
| `created_at` | `DateTimeField(auto_now_add=True)` | DATETIME | `NOT NULL` | Timestamp de criação (UTC) |

### Ordenação padrão

```python
class Meta:
    ordering = ['name']  # FR-007: ordenação alfabética
```

### Propriedade calculada (não persistida)

```
ram_display → str
  if ram_mb >= 1024: return f"{ram_mb // 1024} GB"
  else: return f"{ram_mb} MB"
```

Exemplos:
- `ram_mb = 1024` → `"1 GB"`
- `ram_mb = 4096` → `"4 GB"`
- `ram_mb = 512`  → `"512 MB"`

---

## Validações

### Validações de model (aplicadas antes de salvar)

| Campo | Regra | Mensagem de erro |
|-------|-------|-----------------|
| `name` | Regex `^[a-z0-9][a-z0-9-]*[a-z0-9]$` ou `^[a-z0-9]$` (1 char) | "Nome deve conter apenas letras minúsculas, números e hífens." |
| `name` | `unique=True` (case-insensitive garantido pelo regex de formato) | "Já existe um perfil com este nome." |
| `vcpus` | `>= 1` | "vCPUs deve ser um inteiro positivo (mínimo 1)." |
| `ram_mb` | `>= 1` | "RAM deve ser um valor positivo (mínimo 1 MB)." |

### Validações de serializer (aplicadas na entrada da API)

| Campo de entrada | Regra | Comportamento |
|-----------------|-------|---------------|
| `name` | obrigatório, string | 400 se ausente ou vazio |
| `name` | regex slug lowercase | 400 com mensagem de formato |
| `name` | único no banco | 400 com mensagem de duplicata |
| `vcpus` | obrigatório, inteiro | 400 se ausente ou não-numérico |
| `vcpus` | `>= 1` | 400 se zero ou negativo |
| `ram_value` | obrigatório, inteiro | 400 se ausente ou não-numérico |
| `ram_value` | `>= 1` | 400 se zero ou negativo |
| `ram_unit` | obrigatório, enum: `"MB"` \| `"GB"` | 400 se ausente ou valor inválido |

---

## Campos de entrada vs. saída da API

### Request (POST /api/v1/hardware-profiles/)

```json
{
  "name": "4cpu-4gb",
  "vcpus": 4,
  "ram_value": 4,
  "ram_unit": "GB"
}
```

### Response (201 Created)

```json
{
  "id": 1,
  "name": "4cpu-4gb",
  "vcpus": 4,
  "ram_display": "4 GB",
  "created_at": "2026-06-25T10:00:00Z"
}
```

### Response (GET /api/v1/hardware-profiles/ — item da lista)

```json
{
  "id": 1,
  "name": "4cpu-4gb",
  "vcpus": 4,
  "ram_display": "4 GB",
  "created_at": "2026-06-25T10:00:00Z"
}
```

---

## Perfis-base do projeto

| `name` | `vcpus` | `ram_value` | `ram_unit` | `ram_mb` (armazenado) |
|--------|---------|-------------|------------|----------------------|
| 2cpu-1gb | 2 | 1 | GB | 1024 |
| 2cpu-2gb | 2 | 2 | GB | 2048 |
| 2cpu-4gb | 2 | 4 | GB | 4096 |
| 4cpu-1gb | 4 | 1 | GB | 1024 |
| 4cpu-2gb | 4 | 2 | GB | 2048 |
| 4cpu-4gb | 4 | 4 | GB | 4096 |

---

## Relacionamentos com outras entidades

Nenhum nesta US. Perfis de hardware serão referenciados por configurações de benchmark
(EP-02/US-05+) via chave estrangeira em sprints futuros.
