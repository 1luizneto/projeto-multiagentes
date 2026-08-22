# Quickstart: Usabilidade da Interface Web (RNF-04)

Validação manual, ponta-a-ponta, uma seção por user story (não há suíte automatizada de frontend — research.md, Decisão 4). Pré-requisito comum a todas: backend rodando localmente com pelo menos um `BenchmarkConfig` com `status=COMPLETED` e execuções persistidas com `OllamaMetric`/`ResourceUsageSample` reais (qualquer benchmark já rodado depois da correção da US-15 em 2026-08-17 serve).

## Pré-requisitos

```powershell
# Backend
cd Backend
.\.venv\Scripts\python.exe manage.py runserver

# Frontend (outro terminal)
cd Frontend
npm run dev
```

Ter à mão o `id` de pelo menos dois benchmarks com `status=COMPLETED` (verificar via `GET http://localhost:8000/api/v1/benchmarks/benchmarks/` ou pela lista em `/resultados` depois de implementada a US1).

## US1 — Ver resultados reais de um benchmark finalizado (P1)

1. Abrir `/resultados`. **Esperado**: lista só com benchmarks `COMPLETED` — nenhum em `RUNNING`/`DRAFT`/`READY` aparece.
2. Clicar em um benchmark da lista. **Esperado**: navega para `/resultados/{id}`.
3. Na tela de detalhe, conferir que os valores de RAM pico, CPU%, TTFT e throughput batem com o que `GET /benchmarks/{id}/exportar-resultados/` retorna pra mesma execução (comparar um valor manualmente).
4. Encontrar uma execução cuja amostragem de recursos falhou (`resource_metrics: null` no export) — **Esperado**: a tela indica "indisponível" nessa execução, não `0` nem `—` genérico indistinguível de "zero real".
5. Rolar até a matriz comparativa do benchmark. **Esperado**: combinações com `pareto_optimal: true` estão sinalizadas visualmente; combinações `sem_dados` aparecem vazias, não como erro.
6. (G1) Se possível, filtrar/simular o ambiente até não haver nenhum benchmark `COMPLETED`. **Esperado**: `/resultados` mostra um estado vazio explícito ("Nenhum benchmark finalizado ainda"), não uma tabela em branco sem explicação.
7. (G2) Abrir um benchmark cujas execuções falharam todas (nenhuma `COMPLETED`). **Esperado**: a tela de detalhe renderiza normalmente, cada linha mostrando o erro/status de falha — não uma tela em branco nem erro de renderização.
8. (G4 / SC-001) A partir da tela inicial (`/`), contar os cliques até abrir os resultados de um benchmark: menu lateral → `/resultados` → clicar no benchmark. **Esperado**: no máximo 3 cliques.

## US2 — Avaliar a qualidade das respostas de um benchmark (P2)

1. Escolher um benchmark finalizado sem avaliação prévia (`GET .../avaliacoes/` retorna `current: []`).
2. Na tela de detalhe, clicar "Avaliar Qualidade". **Esperado**: after a resposta do backend, cada execução avaliável passa a exibir nota + justificativa.
3. Clicar "Avaliar Qualidade" de novo, sem marcar reavaliação. **Esperado**: nenhuma nota muda (mesmo `evaluated_at`); só execuções novas (se houver) seriam processadas.
4. Marcar a opção de reavaliação forçada e confirmar. **Esperado**: as notas são recalculadas (novo `evaluated_at`), sem perder o histórico no backend.
5. (Se possível simular) sem `GEMINI_API_KEY` configurada no backend, clicar "Avaliar Qualidade". **Esperado**: mensagem de erro clara na tela, sem travar a UI.
6. (G3) Escolher um benchmark sem nenhuma execução concluída (ou só com execuções sem gabarito) e clicar "Avaliar Qualidade". **Esperado**: a resposta de `avaliar/` vem com `evaluated: []`; a tela explica que não havia nada elegível pra avaliar, em vez de parecer que o botão falhou silenciosamente.

## US3 — Comparar dois benchmarks distintos (P3)

1. Abrir `/comparar` a partir do menu lateral (sem passar por nenhuma outra tela).
2. Selecionar dois benchmarks finalizados diferentes. **Esperado**: métricas de desempenho, qualidade e recursos aparecem lado a lado, com indicação de qual lado é mais favorável em cada métrica (quando aplicável).
3. Tentar selecionar o mesmo benchmark nos dois lados. **Esperado**: mensagem de erro do backend exibida, sem comparação vazia/quebrada.
4. Selecionar um benchmark sem nenhuma execução concluída (se existir um assim no ambiente de teste) como um dos dois lados. **Esperado**: mensagem de erro clara, não uma tela em branco.

## Verificação final (todas as user stories)

- Nenhum componente novo foge do padrão shadcn/ui já usado no resto do sistema (checar visualmente contra `/hardware` ou `/prompts`).
- `benchmarks/[id]` de um benchmark `COMPLETED` mostra o botão "Ver resultados completos →" e ele leva para `/resultados/{id}` correto.
- Buscar por "matriz"/"pareto" na busca do sistema (`command-search`) leva à entrada correta depois da migração de keywords (research.md / plan.md, Project Structure).
