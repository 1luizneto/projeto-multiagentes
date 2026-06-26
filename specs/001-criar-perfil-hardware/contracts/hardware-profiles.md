# API Contract: Hardware Profiles

**Base URL**: `/api/v1/hardware-profiles/`
**Auth**: nenhuma (esta US não inclui autenticação)
**Content-Type**: `application/json`

---

## POST /api/v1/hardware-profiles/

Cria um novo perfil de hardware.

### Request Body

```json
{
  "name": "string",       // slug: [a-z0-9][a-z0-9-]*, obrigatório
  "vcpus": "integer",     // inteiro >= 1, obrigatório
  "ram_value": "integer", // inteiro >= 1, obrigatório
  "ram_unit": "string"    // "MB" | "GB", obrigatório
}
```

### Responses

#### 201 Created — perfil criado com sucesso

```json
{
  "id": 1,
  "name": "4cpu-4gb",
  "vcpus": 4,
  "ram_display": "4 GB",
  "created_at": "2026-06-25T10:00:00Z"
}
```

#### 400 Bad Request — validação falhou

Estrutura de erro padrão DRF (campo → lista de mensagens):

```json
{
  "name": ["Já existe um perfil com este nome."]
}
```

```json
{
  "vcpus": ["vCPUs deve ser um inteiro positivo (mínimo 1)."]
}
```

```json
{
  "ram_unit": ["Unidade inválida. Use 'MB' ou 'GB'."]
}
```

```json
{
  "name": ["Nome deve conter apenas letras minúsculas, números e hífens."]
}
```

---

## GET /api/v1/hardware-profiles/

Lista todos os perfis de hardware, ordenados alfabeticamente pelo nome.

### Query Parameters

Nenhum nesta US.

### Response — 200 OK

```json
[
  {
    "id": 2,
    "name": "2cpu-1gb",
    "vcpus": 2,
    "ram_display": "1 GB",
    "created_at": "2026-06-25T10:00:00Z"
  },
  {
    "id": 3,
    "name": "2cpu-2gb",
    "vcpus": 2,
    "ram_display": "2 GB",
    "created_at": "2026-06-25T10:00:01Z"
  }
]
```

Lista vazia quando nenhum perfil existe:

```json
[]
```

---

## Estrutura de Log (FR-008)

Cada tentativa de criação (sucesso ou falha) emite um registro JSON no log do sistema:

```json
{
  "timestamp": "2026-06-25T10:00:00.123Z",
  "level": "INFO",
  "component": "hardware_profiles",
  "operation": "create_profile",
  "profile_name": "4cpu-4gb",
  "result": "success"
}
```

```json
{
  "timestamp": "2026-06-25T10:00:01.456Z",
  "level": "WARNING",
  "component": "hardware_profiles",
  "operation": "create_profile",
  "profile_name": "4cpu-4gb",
  "result": "error",
  "reason": "duplicate_name"
}
```

Valores possíveis de `result`: `"success"`, `"error"`
Valores possíveis de `reason` (quando `result = "error"`): `"duplicate_name"`, `"invalid_name_format"`, `"invalid_vcpus"`, `"invalid_ram"`
