# Quickstart: validar a feature

## Pré-requisitos

- Ambiente backend já configurado (`Backend/`, `venv`/dependências de `requeriments.txt` instaladas).
- Branch `007-numero-execucoes-impar` / `feature-extra-Validar_Numero_Impar_Execucoes_Benchmark` com a implementação aplicada (model + serializer, ver `data-model.md`).

## 1. Rodar a suíte automatizada

```bash
cd Backend
python manage.py test benchmarks
# ou, se o projeto usar pytest diretamente:
pytest tests/benchmarks/test_api.py tests/benchmarks/test_model.py
```

**Esperado**: todos os testes passam, incluindo os novos casos de `test_api.py` que cobrem o contrato em `contracts/numero-execucoes-validation.md` (rejeição de par, rejeição de ímpar `<5`, aceite de ímpar `>=5`, PATCH sem tocar o campo em benchmark antigo). Nenhum teste pré-existente deve precisar de ajuste (ver `research.md` item 1 — a regra fica só no serializer, fixtures via ORM direto não são afetadas).

## 2. Validar manualmente via API (opcional, complementar aos testes automatizados)

Com o servidor local rodando (`python manage.py runserver`):

```bash
# Deve falhar com 400 ("deve ser ímpar")
curl -s -X POST http://localhost:8000/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{"number_of_executions": 10, ...demais campos obrigatórios...}'

# Deve falhar com 400 ("mínimo é 5")
curl -s -X POST http://localhost:8000/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{"number_of_executions": 3, ...demais campos obrigatórios...}'

# Deve criar normalmente (201)
curl -s -X POST http://localhost:8000/benchmarks/benchmarks/ \
  -H "Content-Type: application/json" \
  -d '{"number_of_executions": 5, ...demais campos obrigatórios...}'
```

*(Substituir `...demais campos obrigatórios...` pelo payload completo — ver exemplos existentes em `Backend/tests/benchmarks/test_api.py`, que já montam um payload válido de `BenchmarkConfig`.)*

## 3. Conferir que o default mudou

```bash
cd Backend
python manage.py shell -c "from benchmarks.models import BenchmarkConfig; print(BenchmarkConfig._meta.get_field('number_of_executions').default)"
```

**Esperado**: `21` (ver `research.md` item 3).

## 4. Conferir a migration

```bash
cd Backend
python manage.py makemigrations --check --dry-run
```

**Esperado**: saída vazia / exit code 0 — nenhuma mudança de model pendente sem migration correspondente (a migration do novo `default` já deve estar commitada).

## Fora do escopo desta validação

Não há nada para testar no `frontend/` nesta entrega — User Story 3 (hint + bloqueio client-side) não foi implementada nesta branch (ver `spec.md`, seção "Escopo desta implementação").
