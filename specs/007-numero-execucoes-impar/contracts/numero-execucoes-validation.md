# Contract: Validação de `number_of_executions`

Não é um endpoint novo — é uma mudança de comportamento em endpoints já existentes.

**Endpoints afetados**: `POST /benchmarks/benchmarks/` e `PATCH`/`PUT /benchmarks/benchmarks/{id}/` (router: `Backend/benchmarks/urls.py`, view: `BenchmarkViewSet`, serializer: `BenchmarkSerializer`).

## Request (campo relevante)

```json
{
  "number_of_executions": 10,
  "...": "demais campos do BenchmarkConfig inalterados"
}
```

## Response — caso rejeitado (novo comportamento)

`HTTP 400 Bad Request`, seguindo o formato padrão de erro de validação do DRF já usado pelos demais campos deste serializer (`validate_slm_models`, `validate_hardware_profiles`):

```json
{
  "number_of_executions": [
    "O número de execuções deve ser ímpar."
  ]
}
```

ou, quando ímpar porém abaixo do mínimo:

```json
{
  "number_of_executions": [
    "O número de execuções deve ser no mínimo 5."
  ]
}
```

*(Texto exato das mensagens fica a critério da implementação — o contrato é: HTTP 400, chave `number_of_executions`, mensagem em português explicando qual das duas regras falhou, conforme FR-005.)*

## Response — caso aceito

`HTTP 201 Created` (POST) ou `HTTP 200 OK` (PATCH/PUT), sem mudança em relação ao comportamento atual — `number_of_executions` ímpar e `>= 5` passa normalmente.

## Casos cobertos por este contrato (rastreio para os testes da Fase de tasks)

| Cenário | Valor enviado | Resultado esperado |
|---|---|---|
| Criação com valor par | `10` | 400, mensagem "deve ser ímpar" |
| Criação com valor ímpar `< 5` | `3` | 400, mensagem "mínimo é 5" |
| Criação com valor ímpar `>= 5` | `5`, `7`, `21` | 201, criado normalmente |
| Edição (PATCH) alterando para valor par | `4` | 400, mesma mensagem da criação |
| Edição (PATCH) de um benchmark antigo com valor inválido, sem tocar o campo | *(campo omitido do payload)* | 200, atualização aceita normalmente (FR-004) |

## Fora deste contrato (não muda)

- `ConfigurationImporter` (importação de arquivo salvo, US-09) não usa este serializer — nenhuma mudança de contrato para esse fluxo (FR-008).
- Demais campos e validações já existentes no `BenchmarkSerializer` (`slm_models`, `hardware_profiles`, etc.) — inalterados.
