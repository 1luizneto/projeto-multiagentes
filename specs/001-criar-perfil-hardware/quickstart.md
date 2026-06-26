# Quickstart: Validação de Criar Perfil de Hardware (US-01)

**Feature**: `specs/001-criar-perfil-hardware/`
**Date**: 2026-06-25

Este guia descreve como validar a feature end-to-end após a implementação.

---

## Pré-requisitos

1. Python 3.11+ disponível no PATH
2. Dependências instaladas: `pip install -r Backend/requirements.txt`
3. Banco de dados inicializado: `python manage.py migrate` (executar em `Backend/`)
4. Servidor rodando: `python manage.py runserver` (executar em `Backend/`)

---

## Cenário 1 — Criar perfil válido (US1 / SC-001)

```bash
curl -X POST http://localhost:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "4cpu-4gb", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"}'
```

**Resultado esperado**: HTTP 201 com body contendo `name`, `vcpus`, `ram_display: "4 GB"`, `created_at`.

---

## Cenário 2 — Rejeitar nome duplicado (FR-002 / SC-002)

```bash
# Após criar "4cpu-4gb" acima, tentar criar novamente:
curl -X POST http://localhost:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "4cpu-4gb", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"}'
```

**Resultado esperado**: HTTP 400 com `{"name": ["Já existe um perfil com este nome."]}`.

---

## Cenário 3 — Rejeitar vCPUs inválido (FR-003 / FR-004)

```bash
# Valor negativo:
curl -X POST http://localhost:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "test-profile", "vcpus": -1, "ram_value": 2, "ram_unit": "GB"}'
```

**Resultado esperado**: HTTP 400 com mensagem de validação no campo `vcpus`.

```bash
# Valor zero:
curl -X POST http://localhost:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "test-profile", "vcpus": 0, "ram_value": 2, "ram_unit": "GB"}'
```

**Resultado esperado**: HTTP 400 com mensagem de validação no campo `vcpus`.

---

## Cenário 4 — Rejeitar nome com formato inválido (FR-005)

```bash
curl -X POST http://localhost:8000/api/v1/hardware-profiles/ \
  -H "Content-Type: application/json" \
  -d '{"name": "4cpu 4gb", "vcpus": 4, "ram_value": 4, "ram_unit": "GB"}'
```

**Resultado esperado**: HTTP 400 com mensagem descrevendo o formato aceito.

---

## Cenário 5 — Listar perfis (US2 / SC-005)

```bash
# Lista vazia (antes de criar qualquer perfil):
curl http://localhost:8000/api/v1/hardware-profiles/
```

**Resultado esperado**: HTTP 200 com `[]`.

```bash
# Após criar perfis, listar:
curl http://localhost:8000/api/v1/hardware-profiles/
```

**Resultado esperado**: HTTP 200 com array ordenado alfabeticamente por `name`.

---

## Cenário 6 — Seeding dos perfis-base (FR-009 / SC-004)

```bash
# Executar em Backend/:
python manage.py seed_hardware_profiles
```

**Resultado esperado**: 6 linhas de output confirmando criação de cada perfil-base.
Depois listar:

```bash
curl http://localhost:8000/api/v1/hardware-profiles/
```

**Resultado esperado**: 6 perfis listados em ordem alfabética (2cpu-1gb, 2cpu-2gb, 2cpu-4gb, 4cpu-1gb, 4cpu-2gb, 4cpu-4gb).

### Idempotência — rodar o command duas vezes

```bash
python manage.py seed_hardware_profiles
python manage.py seed_hardware_profiles  # segunda vez
```

**Resultado esperado**: Segunda execução mostra "Skipped" para todos os 6 perfis; nenhum erro; listagem continua com 6 perfis (sem duplicatas).

---

## Cenário 7 — Verificar log estruturado (FR-008)

Após o Cenário 1, verificar o arquivo/saída de log e confirmar que existe um registro JSON com:

```json
{
  "level": "INFO",
  "component": "hardware_profiles",
  "operation": "create_profile",
  "profile_name": "4cpu-4gb",
  "result": "success"
}
```

---

## Rodar suíte de testes

```bash
# Executar em Backend/:
pytest tests/hardware_profiles/ -v
```

**Resultado esperado**: Todos os testes passam. Verificar cobertura de:
- `test_models.py`: validações de campo, propriedade `ram_display`
- `test_serializers.py`: todos os cenários de validação de input (FR-001 a FR-005)
- `test_views.py`: endpoints POST e GET com cenários de sucesso e erro
