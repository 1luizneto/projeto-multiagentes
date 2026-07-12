# API Contract: Edição de Perfil de Hardware

**Base URL**: `/api/v1/hardware-profiles/`

---

## GET /api/v1/hardware-profiles/{id}/

Retorna os dados de um perfil específico.

**Path parameter**: `id` — identificador inteiro do perfil

**Response 200 OK**:
```json
{
  "id": 1,
  "name": "2cpu-2gb",
  "vcpus": 2,
  "ram_display": "2 GB",
  "created_at": "2026-06-25T10:00:00Z"
}
```

**Response 404 Not Found**:
```json
{ "detail": "No HardwareProfile matches the given query." }
```

---

## PUT /api/v1/hardware-profiles/{id}/

Substitui todos os campos editáveis do perfil. Todos os campos são obrigatórios.

**Request body**:
```json
{
  "name": "2cpu-4gb",
  "vcpus": 2,
  "ram_value": 4,
  "ram_unit": "GB"
}
```

**Response 200 OK** (perfil atualizado):
```json
{
  "id": 1,
  "name": "2cpu-4gb",
  "vcpus": 2,
  "ram_display": "4 GB",
  "created_at": "2026-06-25T10:00:00Z"
}
```

**Response 400 Bad Request** — nome duplicado:
```json
{ "name": ["Já existe um perfil com este nome."] }
```

**Response 400 Bad Request** — excede capacidade do host:
```json
{
  "vcpus": ["Excede a capacidade do host. Disponível: 4 vCPUs."],
  "ram_value": ["Excede a RAM utilizável do host. Disponível: 7372 MB."]
}
```

**Response 503 Service Unavailable** — falha na detecção de hardware:
```json
{ "detail": "Não foi possível detectar o hardware do host. Verifique as permissões do sistema." }
```

**Response 404 Not Found** — perfil não encontrado:
```json
{ "detail": "No HardwareProfile matches the given query." }
```

---

## PATCH /api/v1/hardware-profiles/{id}/

Atualiza parcialmente o perfil. Apenas os campos enviados são alterados.

**Request body** (apenas os campos a alterar):
```json
{ "vcpus": 4 }
```

ou

```json
{ "name": "4cpu-2gb", "vcpus": 4 }
```

**Nota**: `ram_value` e `ram_unit` são interdependentes — se enviado um, o outro também deve ser enviado.

**Response 200 OK**: mesmo formato do PUT.

**Responses de erro**: mesmos códigos e formatos do PUT.

---

## Campos da resposta

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `id` | inteiro | Identificador único |
| `name` | string | Nome do perfil (slug) |
| `vcpus` | inteiro | Número de vCPUs |
| `ram_display` | string | RAM formatada ("2 GB" ou "512 MB") |
| `created_at` | ISO-8601 | Data de criação (imutável) |
