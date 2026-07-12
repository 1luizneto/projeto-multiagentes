# API Contract: Exclusão de Perfil de Hardware

**Base URL**: `/api/v1/hardware-profiles/`

---

## DELETE /api/v1/hardware-profiles/{id}/?confirm=true

Exclui permanentemente um perfil de hardware existente. A exclusão só é efetivada se o query param `confirm=true` estiver presente.

**Path parameter**: `id` — identificador inteiro do perfil

**Query parameter**: `confirm` — obrigatório, deve ser exatamente `true` para a exclusão ser efetivada

**Response 204 No Content** (exclusão bem-sucedida, `confirm=true`):

Corpo vazio.

**Response 400 Bad Request** — confirmação ausente ou inválida (perfil MANTIDO):
```json
{ "detail": "Confirmação obrigatória: envie o parâmetro confirm=true para excluir este perfil." }
```

**Response 404 Not Found** — perfil não encontrado (inclusive em tentativas repetidas de excluir o mesmo perfil):
```json
{ "detail": "No HardwareProfile matches the given query." }
```

---

## Notas

- A checagem de `confirm=true` ocorre **antes** da tentativa de exclusão — se ausente/inválido, a operação retorna 400 sem consultar ou alterar o banco.
- A checagem de existência do perfil (404) segue o mesmo comportamento padrão do DRF (`get_object()`) já usado em GET/PUT/PATCH.
- Não há corpo de requisição — apenas o query param `confirm`.
- Não há efeito em outros recursos: exclusão não afeta registros de execução de benchmark (ver `research.md`, Decisão 3 — não há FK reversa neste app).
