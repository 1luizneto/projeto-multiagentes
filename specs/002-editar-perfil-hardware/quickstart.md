# Quickstart: Validação da Edição de Perfil de Hardware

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

### 2. Buscar perfil por ID (GET detalhe)

```bash
curl http://localhost:8000/api/v1/hardware-profiles/1/
```

**Resultado esperado**: HTTP 200 com os dados do perfil.

---

### 3. Atualização completa (PUT)

```bash
curl -X PUT http://localhost:8000/api/v1/hardware-profiles/1/ \
  -H "Content-Type: application/json" \
  -d '{"name": "2cpu-4gb", "vcpus": 2, "ram_value": 4, "ram_unit": "GB"}'
```

**Resultado esperado**: HTTP 200 com `name: "2cpu-4gb"` e `ram_display: "4 GB"`.

---

### 4. Atualização parcial (PATCH — apenas vCPUs)

```bash
curl -X PATCH http://localhost:8000/api/v1/hardware-profiles/1/ \
  -H "Content-Type: application/json" \
  -d '{"vcpus": 1}'
```

**Resultado esperado**: HTTP 200 com `vcpus: 1`; nome e RAM inalterados.

---

### 5. Renomear para o mesmo nome (deve ser aceito)

```bash
curl -X PATCH http://localhost:8000/api/v1/hardware-profiles/1/ \
  -H "Content-Type: application/json" \
  -d '{"name": "2cpu-4gb"}'
```

**Resultado esperado**: HTTP 200 (não deve falhar por "nome duplicado").

---

### 6. Rejeitar nome duplicado de outro perfil

```bash
# Primeiro, cria um segundo perfil
curl -X POST http://localhost:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "4cpu-4gb", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"}'

# Tenta renomear o perfil 1 para o nome do perfil 2
curl -X PATCH http://localhost:8000/api/v1/hardware-profiles/1/ \
  -H "Content-Type: application/json" \
  -d '{"name": "4cpu-4gb"}'
```

**Resultado esperado**: HTTP 400 com `{"name": ["Já existe um perfil com este nome."]}`.

---

### 7. Rejeitar recursos acima da capacidade do host

```bash
curl -X PATCH http://localhost:8000/api/v1/hardware-profiles/1/ \
  -H "Content-Type: application/json" \
  -d '{"vcpus": 9999}'
```

**Resultado esperado**: HTTP 400 com a mensagem informando o limite real de vCPUs do host.

---

### 8. Perfil inexistente retorna 404

```bash
curl -X PUT http://localhost:8000/api/v1/hardware-profiles/9999/ \
  -H "Content-Type: application/json" \
  -d '{"name": "ghost", "vcpus": 1, "ram_value": 512, "ram_unit": "MB"}'
```

**Resultado esperado**: HTTP 404.

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/hardware_profiles/ -v
```

Todos os 89 testes existentes + os novos de update devem passar.
