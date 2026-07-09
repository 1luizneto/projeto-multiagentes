# Quickstart: Validação da Exclusão de Perfil de Hardware

## Pré-requisitos

- Django server rodando: `cd Backend && python manage.py runserver`
- Pelo menos um perfil criado (via POST ou seed)

## Cenários de Validação

### 1. Criar perfil base para os testes

```bash
curl -X POST http://localhost:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "2cpu-2gb", "vcpus": 2, "ram_value": 2, "ram_unit": "GB"}'
```

**Resultado esperado**: HTTP 201 com `id` do perfil criado.

---

### 2. Tentar excluir sem confirmação (deve ser rejeitado)

```bash
curl -X DELETE http://localhost:8000/api/v1/hardware-profiles/1/
```

**Resultado esperado**: HTTP 400 com `{"detail": "Confirmação obrigatória: envie o parâmetro confirm=true para excluir este perfil."}`. O perfil continua existindo.

---

### 3. Confirmar que o perfil ainda existe

```bash
curl http://localhost:8000/api/v1/hardware-profiles/1/
```

**Resultado esperado**: HTTP 200 — perfil intacto após a tentativa rejeitada.

---

### 4. Excluir com confirmação (DELETE + confirm=true)

```bash
curl -X DELETE "http://localhost:8000/api/v1/hardware-profiles/1/?confirm=true"
```

**Resultado esperado**: HTTP 204, corpo vazio.

---

### 5. Verificar que o perfil não aparece mais na listagem

```bash
curl http://localhost:8000/api/v1/hardware-profiles/
```

**Resultado esperado**: HTTP 200 — o perfil id=1 não está mais na lista.

---

### 6. Excluir novamente o mesmo perfil (idempotência / 404)

```bash
curl -X DELETE "http://localhost:8000/api/v1/hardware-profiles/1/?confirm=true"
```

**Resultado esperado**: HTTP 404 — perfil já foi removido.

---

### 7. Excluir perfil inexistente

```bash
curl -X DELETE "http://localhost:8000/api/v1/hardware-profiles/9999/?confirm=true"
```

**Resultado esperado**: HTTP 404.

---

### 8. Confirmação com valor inválido é tratada como ausente

```bash
curl -X DELETE "http://localhost:8000/api/v1/hardware-profiles/2/?confirm=yes"
```

**Resultado esperado**: HTTP 400 (mesmo comportamento do cenário 2) — apenas `confirm=true` (string exata) é aceito.

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/hardware_profiles/ -v
```

Todos os testes existentes (US-01, US-02, US-04) + os novos casos de exclusão (400 sem confirmação, 204 com confirmação, 404 inexistente/repetido, log estruturado) devem passar.
