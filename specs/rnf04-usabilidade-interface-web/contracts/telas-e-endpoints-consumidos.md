# Contrato: Telas ↔ Endpoints Consumidos (RNF-04)

Nenhum endpoint novo. Esta feature só consome contratos já existentes e estáveis. Este documento é o mapa de qual tela chama qual endpoint — os schemas completos de request/response ficam nos contratos originais linkados.

## `/resultados` (lista de benchmarks finalizados)

| Endpoint | Método | Contrato original | Uso nesta tela |
|---|---|---|---|
| `/benchmarks/benchmarks/` | GET | já consumido hoje, sem contrato dedicado | busca todos os benchmarks; filtro `status === "COMPLETED"` aplicado no cliente (research.md, Decisão 2) |

## `/resultados/[id]` (detalhe de um benchmark)

| Endpoint | Método | Contrato original | Uso nesta tela |
|---|---|---|---|
| `/benchmarks/{id}/exportar-resultados/` | GET | `specs/019-exportar-resultados-json/contracts/exportar-resultados.md` | fonte principal — respostas geradas, `latency_metrics`, `resource_metrics`, `quality_evaluation` por execução |
| `/benchmarks/{id}/matriz-comparativa/` | GET | `specs/020c-matriz-comparativa-pareto/contracts/matriz-comparativa.md` | grade modelo × perfil daquele benchmark, com `pareto_optimal` |
| `/benchmarks/{id}/avaliar/` | POST | `specs/022-avaliar-qualidade-respostas/contracts/avaliar-qualidade.md` | botão "Avaliar Qualidade" — `{ "forcar_reavaliacao": false }` por padrão; a UI oferece a opção de marcar `true` |
| `/benchmarks/{id}/avaliacoes/` | GET | `specs/022-avaliar-qualidade-respostas/contracts/avaliar-qualidade.md` | usado só para refletir o estado logo após disparar `avaliar/` (ou ao entrar na tela, se preferível recarregar via `exportar-resultados/` — decisão de implementação, não de contrato) |

**Erros a tratar nesta tela**:
- `avaliar/` → `400` com `{"error": "..."}` quando `GEMINI_API_KEY` não está configurada no backend (FR-009) — exibir a mensagem de erro tal como veio, não reformular.
- Qualquer um dos quatro endpoints → `404` quando `{id}` não existe — tela não deveria chegar nesse estado a partir da lista (FR-002), mas trata o caso (link direto/stale).

## `/comparar` (comparação entre dois benchmarks)

| Endpoint | Método | Contrato original | Uso nesta tela |
|---|---|---|---|
| `/benchmarks/benchmarks/` | GET | já consumido hoje | popula os dois seletores (benchmark A / benchmark B), filtrado por `status === "COMPLETED"` |
| `/benchmarks/benchmarks/comparar/?benchmark_a=&benchmark_b=` | GET | `specs/021-comparar-benchmarks-distintos/contracts/comparar-benchmarks.md` | dispara ao selecionar os dois benchmarks |

**Erros a tratar nesta tela** (FR-010, US3 Acceptance Scenario 2 — todos já definidos pelo contrato original):
- `400` — mesmo benchmark nos dois lados.
- `400` — um dos dois sem nenhuma execução `COMPLETED`.
- `400` — parâmetro ausente ou não é UUID válido (não deveria ocorrer vindo de um seletor, mas o contrato prevê).
- `404` — algum dos dois ids não existe.

Em todos os casos, exibir a mensagem de `error` do backend, sem reformular ou esconder o motivo (mesmo padrão do restante do sistema).

## `benchmarks/[id]` (tela de execução/progresso já existente)

| Mudança | Observação |
|---|---|
| Botão "Ver resultados completos →" | aparece quando o benchmark alcança `status === "COMPLETED"`; link para `/resultados/{id}`. Nenhum endpoint novo — só navegação. |
