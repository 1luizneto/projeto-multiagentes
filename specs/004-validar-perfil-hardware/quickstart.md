# Quickstart: Validação de Perfil contra Hardware Real

**Feature**: US-04
**Prerequisites**: US-01 implementada e funcionando (`POST /api/v1/hardware-profiles/` retorna 201)

---

## Setup

```bash
cd Backend
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py runserver
```

---

## Cenário 1 — Consultar recursos disponíveis do host

```bash
curl http://127.0.0.1:8000/api/v1/hardware-profiles/host-info/
```

**Esperado — 200 OK**:
```json
{
  "vcpus": <número real de CPUs do host>,
  "ram_total_mb": <RAM total do host em MB>,
  "ram_reserve_mb": <10% da RAM ou 512 MB, o que for maior>,
  "ram_usable_mb": <ram_total_mb - ram_reserve_mb>
}
```

**Verificação**: `ram_reserve_mb` deve ser `max(int(ram_total_mb * 0.10), 512)`.

---

## Cenário 2 — Criar perfil dentro dos limites (deve ser aceito)

Use os valores do Cenário 1 para garantir que o perfil cabe no host:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "1cpu-512mb", "vcpus": 1, "ram_value": 512, "ram_unit": "MB"}'
```

**Esperado — 201 Created** (desde que o host tenha pelo menos 1 vCPU e 512 MB utilizáveis).

---

## Cenário 3 — Criar perfil com RAM acima do limite (deve ser rejeitado)

Descubra a RAM total do host pelo Cenário 1 e envie um valor acima de `ram_usable_mb`:

```bash
# Exemplo: host com 8 GB → ram_usable_mb ≈ 7373 MB → solicitar 8192 MB deve falhar
curl -X POST http://127.0.0.1:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "2cpu-8gb", "vcpus": 2, "ram_value": 8192, "ram_unit": "MB"}'
```

**Esperado — 400 Bad Request**:
```json
{
  "ram_value": ["Excede a RAM utilizável do host. Disponível: 7373 MB (7 GB)."]
}
```

---

## Cenário 4 — Criar perfil com vCPUs acima do limite (deve ser rejeitado)

```bash
# Solicitar mais vCPUs do que o host possui
curl -X POST http://127.0.0.1:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "999cpu-1gb", "vcpus": 999, "ram_value": 1, "ram_unit": "GB"}'
```

**Esperado — 400 Bad Request**:
```json
{
  "vcpus": ["Excede a capacidade do host. Disponível: <N> vCPUs."]
}
```

---

## Cenário 5 — Validações de US-01 ainda funcionam

```bash
curl -X POST http://127.0.0.1:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "NOME INVÁLIDO", "vcpus": 0, "ram_value": -1, "ram_unit": "KB"}'
```

**Esperado — 400 Bad Request** com erros em `name`, `vcpus`, `ram_value`, `ram_unit` (validações de formato têm prioridade sobre validação de hardware).

---

## Cenário 6 — Testes automatizados

```bash
cd Backend
.venv\Scripts\pytest.exe tests/hardware_profiles/ -v
```

**Esperado**: todos os testes passando, incluindo os novos de validação de hardware (com psutil mockado).

---

## Referências

- Contrato host-info: [`contracts/host-info.md`](contracts/host-info.md)
- Contrato criação (atualizado): [`contracts/hardware-profiles-create.md`](contracts/hardware-profiles-create.md)
- Data model: [`data-model.md`](data-model.md)
- Decisões técnicas: [`research.md`](research.md)
