---
description: "Task list — RNF-04 Usabilidade da Interface Web (Resultados, Avaliação e Comparação de Benchmarks)"
---

# Tasks: Usabilidade da Interface Web — Resultados, Avaliação e Comparação de Benchmarks (RNF-04)

**Input**: Design documents from `specs/rnf04-usabilidade-interface-web/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅ | quickstart.md ✅

**Tests**: Não incluídas como tarefas dedicadas. Nenhuma mudança de backend/core nesta feature (plan.md Summary — os 5 endpoints consumidos já existem, já testados: US-19/020c/021/022/022a), e o projeto não tem suíte automatizada de frontend estabelecida (research.md Decisão 4). Validação é manual, ponta-a-ponta por user story, via `quickstart.md` — cada fase termina numa tarefa de confirmação desses cenários.

**Organization**: Tarefas agrupadas por user story (spec.md) para entrega e teste independentes.

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependências pendentes)
- **[Story]**: US1 = Ver resultados reais de um benchmark finalizado | US2 = Avaliar a qualidade das respostas de um benchmark | US3 = Comparar dois benchmarks distintos
- Caminhos absolutos a partir de `Frontend/src/`

## Path Conventions

- **Rotas**: `Frontend/src/app/` (App Router do Next.js — cada pasta é uma rota, `page.tsx` é o conteúdo)
- **Navegação/sidebar**: `Frontend/src/lib/site-nav.ts`, `Frontend/src/components/app-sidebar.tsx`
- **Componentes shadcn/ui**: `Frontend/src/components/ui/` (já instalados: `card`, `table`, `select`, `switch`, `dialog`, `alert`, `alert-dialog`, `badge`, `skeleton`, `sonner`, `popover`, `tooltip` — nenhum componente novo previsto, ver plan.md Technical Context)
- **`Backend/` não é tocado nesta feature** (plan.md Summary/research.md Decisão 1)

---

## Phase 1: Foundational (Blocking Prerequisites)

**Purpose**: Reorganizar os arquivos de rota antes de qualquer US poder adaptar o conteúdo — sem isso, não há onde colocar o trabalho de US1/US2/US3 sem quebrar `/resultados` no meio do caminho.

**⚠️ CRÍTICO**: Nenhuma US pode começar antes desta fase estar completa.

- [X] T001 Mover o conteúdo atual de `Frontend/src/app/resultados/page.tsx` para um arquivo novo `Frontend/src/app/resultados/[id]/page.tsx`, preservando toda a lógica existente (filtros, gráficos, inspetor de respostas) intacta como ponto de partida a ser adaptado nas fases seguintes — plan.md Project Structure
- [X] T002 Criar `Frontend/src/app/resultados/page.tsx` novo (placeholder simples, ex.: um `Card` "carregando lista..."), pra rota não ficar 404 enquanto US1 implementa a lista de verdade (depende de T001)
- [X] T003 [P] Criar `Frontend/src/app/comparar/page.tsx` novo (placeholder vazio) — US3 implementa depois; arquivo independente de T001/T002

**Checkpoint**: As três rotas existem fisicamente (`/resultados`, `/resultados/[id]`, `/comparar`), sem quebrar navegação — pronto pra US1/US2/US3 preencherem o conteúdo.

---

## Phase 2: User Story 1 — Ver resultados reais de um benchmark finalizado (Priority: P1) 🎯 MVP

**Goal**: `/resultados` lista os benchmarks finalizados; `/resultados/[id]` mostra os resultados de um deles com métricas reais (TTFT, throughput, RAM, CPU, clock, temperatura) e a matriz comparativa/Pareto daquele benchmark.

**Independent Test**: Com um benchmark `COMPLETED` já no sistema, abrir `/resultados`, clicar nele, e conferir que os números batem com `GET /benchmarks/{id}/exportar-resultados/` e `GET /benchmarks/{id}/matriz-comparativa/` — não mais um placeholder ou proxy incorreto (spec.md, US1 Independent Test).

### Implementação para User Story 1

- [X] T004 [P] [US1] Implementar `Frontend/src/app/resultados/page.tsx` como lista de benchmarks finalizados: buscar `GET /benchmarks/benchmarks/` via `fetchAPI` (`Frontend/src/lib/api.ts`), filtrar no cliente por `status === "COMPLETED"` (research.md Decisão 2), renderizar em `Card`/`Table` (nome, data, nº de execuções) com link para `/resultados/{id}` — FR-001/FR-002, data-model.md "Benchmark Finalizado" (depende de T002). **Edge case (spec.md)**: quando o filtro resulta em lista vazia (nenhum benchmark `COMPLETED` ainda), exibir um estado vazio explícito (ex.: `Card` "Nenhum benchmark finalizado ainda"), nunca uma tabela/grid em branco sem explicação
- [X] T005 [P] [US1] Em `Frontend/src/app/resultados/[id]/page.tsx`, trocar a fonte de dados de `GET /benchmarks/execucoes/?benchmark={id}` para `GET /benchmarks/{id}/exportar-resultados/`, atualizando o tipo `ExecutionRow` (hoje local ao arquivo) para refletir os blocos reais `latency_metrics`/`resource_metrics`/`quality_evaluation` — contracts/telas-e-endpoints-consumidos.md, data-model.md "Resultado de Execução" (depende de T001)
- [X] T006 [US1] Na mesma tela, substituir toda leitura de `response_time` como se fosse TTFT e de `metrics.ram_peak_gb`/`metrics.ram_gb` (chaves que nunca existiam — eram o proxy de qualidade Jaccard) pelos campos reais `latency_metrics.ttft_ms`, `latency_metrics.tokens_per_second`, `resource_metrics.peak_ram_mb`, `resource_metrics.avg_cpu_percent`, e passar a exibir também `avg_cpu_freq_mhz`/`avg_temperature_celsius` (antes ausentes da tela) — FR-003 (depende de T005, mesmo arquivo)
- [X] T007 [US1] Na mesma tela, adicionar indicação explícita ("indisponível") quando `latency_metrics`/`resource_metrics` vier `null` pra uma execução, em vez de exibir `0` ou `—` genérico indistinguível de zero real — FR-004 (depende de T006, mesmo arquivo). **Edge case (spec.md)**: um benchmark cujas execuções falharam todas (nenhuma `COMPLETED`, `generated_response` ausente em todas) deve renderizar a lista normalmente com cada linha mostrando o `error`/status de falha — nunca uma tela em branco ou erro de renderização por falta de dado de sucesso
- [X] T008 [US1] Na mesma tela, buscar `GET /benchmarks/{id}/matriz-comparativa/` e renderizar a grade modelo × perfil com `pareto_optimal` sinalizado visualmente (ex.: `Badge` diferenciado nas células `true`; células `sem_dados` vazias, não como erro) — FR-005, data-model.md "Célula da Matriz Comparativa" (depende de T007, mesmo arquivo)
- [X] T009 [P] [US1] Atualizar `Frontend/src/lib/site-nav.ts`: a entrada de `/resultados` passa a descrever a lista de benchmarks (não mais "matriz, grafico, tradeoff, pareto" nas keywords — essas saem daqui e vão pra entrada nova de `/comparar` em US3, T020) — plan.md Project Structure (arquivo independente das tarefas acima)
- [X] T010 [US1] Validar manualmente os 5 cenários "US1" de `specs/rnf04-usabilidade-interface-web/quickstart.md`, incluindo a contagem de cliques do SC-001 (menu lateral → `/resultados` → clicar no benchmark → `/resultados/{id}`: confirmar que são ≤3 cliques a partir da tela inicial) (depende de T004, T006, T007, T008, T009)

**Checkpoint**: User Story 1 completa e testável de forma independente — lista + detalhe com dados reais + matriz/Pareto.

---

## Phase 3: User Story 2 — Avaliar a qualidade das respostas de um benchmark (Priority: P2)

**Goal**: Botão "Avaliar Qualidade" em `/resultados/[id]` dispara `POST /benchmarks/{id}/avaliar/` e passa a exibir nota + justificativa por execução, sem reavaliar por padrão o que já foi avaliado.

**Independent Test**: Abrir um benchmark concluído sem avaliação prévia, clicar "Avaliar Qualidade", ver notas aparecerem; reabrir depois e confirmar que persistem sem nova avaliação, a menos que peça reavaliação explicitamente (spec.md, US2 Independent Test).

### Implementação para User Story 2

- [X] T011 [US2] Em `Frontend/src/app/resultados/[id]/page.tsx`, adicionar botão "Avaliar Qualidade" com um `Switch` (já existente, `components/ui/switch.tsx`) para marcar `forcar_reavaliacao`; ao clicar, `POST /benchmarks/{id}/avaliar/` via `fetchAPI` com `{ forcar_reavaliacao }` (default `false`) — FR-006/FR-007, contracts/telas-e-endpoints-consumidos.md (depende de T008, mesmo arquivo)
- [X] T012 [US2] Na mesma tela, depois da resposta de `avaliar/` (ou ao recarregar via `exportar-resultados/`), exibir `quality_evaluation.score` (%) e `quality_evaluation.rationale` por execução (ex.: texto longo num `Tooltip`/`Dialog`) — FR-008 (depende de T011, mesmo arquivo). **Edge case (spec.md)**: quando a resposta de `avaliar/` vem com `evaluated: []` e nenhuma execução elegível (todas em `missing_ground_truth`/`not_completed` — benchmark sem nada pra avaliar), exibir uma mensagem explicando o motivo (ex.: "Nenhuma execução com gabarito/concluída pra avaliar"), nunca um botão que parece ter falhado silenciosamente
- [X] T013 [US2] Na mesma tela, tratar a resposta `400` de `avaliar/` (GEMINI_API_KEY ausente no backend) exibindo a mensagem de `error` via toast (`sonner`, já em uso no projeto) ou `Alert`, sem travar a tela — FR-009 (depende de T011, mesmo arquivo)
- [X] T014 [US2] Na mesma tela, exibir estado de carregamento no botão (`Skeleton`/spinner) enquanto `avaliar/` está em andamento — pode demorar, é uma chamada externa por execução (spec.md, Edge Cases) (depende de T011, mesmo arquivo)
- [X] T015 [US2] Validar manualmente os 5 cenários "US2" de `specs/rnf04-usabilidade-interface-web/quickstart.md` (depende de T012, T013, T014). **Nota de validação**: cenários 1-4 confirmados contra o backend real (GEMINI_API_KEY já configurada no dev) — `evaluated`/`kept` no formato esperado, reavaliação sem `forcar_reavaliacao` mantém notas, com `forcar_reavaliacao` reprocessa (registros de teste apagados depois, ver histórico da sessão). Cenário 5 (sem `GEMINI_API_KEY`) **não testado** — o dev já tem chave real configurada e não deveria ser removida só pra este teste; revisão de código do path de erro (`APIError`/status 400) feita, mas sem exercício real. Sem clique-a-clique em navegador (sem `chromium-cli`/Playwright neste ambiente) — `next build` limpo é o substituto usado.

**Checkpoint**: User Stories 1 e 2 funcionam de forma independente — resultados reais + avaliação de qualidade acionável pela UI.

---

## Phase 4: User Story 3 — Comparar dois benchmarks distintos (Priority: P3)

**Goal**: Tela `/comparar`, acessível pelo menu lateral, compara exatamente dois benchmarks finalizados lado a lado (desempenho, qualidade, recursos, diferenças de configuração).

**Independent Test**: Com dois benchmarks finalizados no sistema, abrir `/comparar`, selecionar os dois, e ver as métricas equivalentes de ambos lado a lado, com as diferenças relevantes destacadas (spec.md, US3 Independent Test).

### Implementação para User Story 3

- [X] T016 [US3] Implementar `Frontend/src/app/comparar/page.tsx`: dois seletores (`Select`, já existente) de benchmarks finalizados, reaproveitando `GET /benchmarks/benchmarks/` filtrado client-side por `status === "COMPLETED"` (mesmo padrão de T004); ao escolher os dois, disparar `GET /benchmarks/benchmarks/comparar/?benchmark_a=&benchmark_b=` — FR-010, data-model.md "Comparação entre Benchmarks" (depende de T003)
- [X] T017 [US3] Na mesma tela, renderizar `metrics.performance`/`metrics.resources`/`metrics.quality`/`metrics.disk` lado a lado, destacando `favorable` (ex.: ícone/cor no lado vencedor; nada quando `favorable` vier `null`) — FR-011 (depende de T016, mesmo arquivo)
- [X] T018 [US3] Na mesma tela, renderizar `config_diff` (`identical`, `differences[]`, `models.common/only_a/only_b`, `hardware_profiles.common/only_a/only_b`) — completa o payload de `comparar` (depende de T017, mesmo arquivo)
- [X] T019 [US3] Na mesma tela, tratar os 4 casos de erro do contrato (mesmo benchmark nos dois lados, benchmark sem execução `COMPLETED`, parâmetro inválido, 404) exibindo a mensagem de `error` do backend — FR-010, spec.md US3 Acceptance Scenario 2 (depende de T016, mesmo arquivo)
- [X] T020 [P] [US3] Adicionar item "Comparar" em `Frontend/src/components/app-sidebar.tsx` (`navItems`) e nova entrada em `Frontend/src/lib/site-nav.ts`, herdando as keywords de matriz/pareto/tradeoff que saíram de `/resultados` em T009 — FR-012 (arquivos independentes de T016-T019)
- [X] T021 [US3] Validar manualmente os 4 cenários "US3" de `specs/rnf04-usabilidade-interface-web/quickstart.md` (depende de T018, T019, T020). **Nota de validação**: os 3 formatos de erro do contrato (mesmo benchmark nos dois lados, id inexistente, parâmetros ausentes) confirmados contra o backend real via GET direto — batem exatamente com o tratamento de erro da tela. O caso de sucesso também foi confirmado — usuário rodou um segundo benchmark até `COMPLETED` e testou a tela `/comparar` no navegador com 2 benchmarks reais: funcionou (2026-08-23).

**Checkpoint**: Todas as 3 User Stories completas e independentemente testáveis.

---

## Phase 5: Polish & Cross-Cutting Concerns

**Purpose**: Fechar as pontas que atravessam as 3 US — atalho de navegação, consistência visual, regressão.

- [X] T022 [P] Adicionar botão "Ver resultados completos →" em `Frontend/src/app/benchmarks/[id]/page.tsx`, visível quando `config.status === "COMPLETED"`, linkando para `/resultados/{id}` — plan.md Project Structure (arquivo não tocado por nenhuma US anterior)
- [X] T023 [P] Revisar visualmente as 3 telas novas/alteradas (`/resultados`, `/resultados/[id]`, `/comparar`) contra `/hardware` ou `/prompts`, confirmando uso consistente de componentes shadcn/ui, sem HTML cru fora do padrão — FR-014
- [X] T024 Rodar `npx tsc --noEmit` e `npx eslint .` em `Frontend/`, confirmar que esta feature não introduz erro novo (warnings pré-existentes de `react-hooks/set-state-in-effect` etc. não são desta feature)
- [X] T025 Validar a seção "Verificação final" de `specs/rnf04-usabilidade-interface-web/quickstart.md` (depende de T022, T023, T024). **Nota de validação**: os 3 itens confirmados por revisão de código + `next build` (sem `chromium-cli`/Playwright neste ambiente pra clique-a-clique real): (1) grep por `<button>`/`<input>`/`<select>` cru nas 3 telas não encontrou nada fora do padrão shadcn/ui; (2) botão "Ver resultados completos →" confirmado em `benchmarks/[id]/page.tsx` (T022), condicionado a `isCompleted`, link pra `/resultados/{id}`; (3) `site-nav.ts` confirmado — keywords "matriz"/"pareto"/"tradeoff" só existem na entrada `/comparar`, `/resultados` não tem mais nenhuma delas. Usuário confirmou manualmente no navegador, com dado real, US1/US2 (checkpoints anteriores) e agora US3 — /comparar testada com 2 benchmarks reais (2026-08-23), funcionou.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 1)**: Sem dependências — iniciar imediatamente. BLOQUEIA todas as US.
- **US1 (Phase 2)**: Depende de Phase 1 completa (arquivos `[id]`/lista precisam existir no lugar certo)
- **US2 (Phase 3)**: Depende de Phase 1 e da tela de detalhe de US1 já estar adaptada (T008) — o botão "Avaliar Qualidade" é acrescentado à mesma tela, não uma rota nova
- **US3 (Phase 4)**: Depende de Phase 1 (T003) — não depende de US1/US2 tecnicamente (rota própria, endpoint próprio), mas reaproveita o padrão de filtro client-side estabelecido em T004
- **Polish (Phase 5)**: Depende de todas as US desejadas estarem completas

### User Story Dependencies

- **US1 (P1)**: Pode começar após Phase 1 — sem dependência de outras US
- **US2 (P2)**: Depende de US1 estar com a tela de detalhe pronta (T008) — é uma adição à mesma tela, não uma feature isolável de fato
- **US3 (P3)**: Pode começar após Phase 1, em paralelo com US1/US2 (rota e arquivo próprios) — só compartilha o padrão de filtro client-side de benchmarks, não código

### Within Each User Story

- T005-T008 (US1) e T011-T014 (US2) tocam o mesmo arquivo (`resultados/[id]/page.tsx`) — sequenciais entre si, nunca `[P]`
- T016-T019 (US3) tocam o mesmo arquivo (`comparar/page.tsx`) — sequenciais entre si
- Tarefas de navegação (T009, T020) são arquivos separados — podem rodar em paralelo com a implementação da tela correspondente

### Parallel Opportunities

- T003 pode rodar em paralelo com T001 (arquivos diferentes) — T002 depende de T001 (mesmo caminho)
- T004 (lista) e T005 (detalhe) podem rodar em paralelo — arquivos diferentes, cada um só depende de Foundational
- T009 (site-nav.ts) pode rodar em paralelo com T004-T008 — arquivo independente
- T020 (sidebar + nav) pode rodar em paralelo com T016-T019 — arquivos independentes
- T022/T023 (Polish) podem rodar em paralelo entre si — arquivos/naturezas diferentes

---

## Parallel Example: User Story 1

```bash
# Depois de Phase 1 completa, em paralelo:
Task: T004 — Frontend/src/app/resultados/page.tsx (lista)
Task: T005 — Frontend/src/app/resultados/[id]/page.tsx (troca de fonte de dados)
Task: T009 — Frontend/src/lib/site-nav.ts (nav)
```

## Parallel Example: User Story 3

```bash
# Em paralelo, a qualquer momento depois de T003:
Task: T016 (+ T017, T018, T019 em sequência) — Frontend/src/app/comparar/page.tsx
Task: T020 — Frontend/src/components/app-sidebar.tsx + Frontend/src/lib/site-nav.ts
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Foundational
2. Completar Phase 2: User Story 1
3. **PARAR e VALIDAR**: cenários "US1" do quickstart.md
4. Demo: abrir um benchmark concluído real e conferir que RAM/CPU/TTFT/matriz batem com o backend

### Incremental Delivery

1. Foundational → rotas no lugar certo
2. US1 → resultados reais + matriz/Pareto → checkpoint (MVP!)
3. US2 → avaliação de qualidade acionável pela UI → checkpoint
4. US3 → comparação entre dois benchmarks, tela nova no menu → checkpoint final
5. Polish → atalho de navegação, consistência visual, lint/typecheck limpos

### Parallel Team Strategy

Com múltiplos desenvolvedores, após Phase 1:
- Dev A: US1 (lista + detalhe com dados reais + matriz) — a mais longa/central, bloqueia US2
- Dev B: US3 (tela de comparação) — independente, pode começar em paralelo com US1
- US2 só começa depois que US1 (T008) estiver pronta, pela dependência real de arquivo

---

## Notes

- `[P]` = arquivos diferentes, sem dependências pendentes
- Nenhuma tarefa de teste automatizado — validação manual via quickstart.md, uma vez por US (T010, T015, T021) e uma final (T025) — ver nota "Tests" no topo
- Nenhuma mudança em `Backend/` — todos os 5 endpoints consumidos já existem e já são testados (plan.md Summary)
- `resultados/[id]/page.tsx` é tocado por T005-T008 (US1) e T011-T014 (US2) — sequencial, sem conflito de merge esperado se feito nessa ordem
- Commit recomendado após cada checkpoint de fase (Foundational, US1 T010, US2 T015, US3 T021, Polish T025)

---

## Phase 6: Convergence

**Purpose**: Gap encontrado por `/speckit-converge` (2026-08-23) numa varredura FR-a-FR do estado atual do código contra spec.md/plan.md — ver relatório completo na sessão que gerou esta fase.

- [X] T026 Adicionar clock (`resource_metrics.avg_cpu_freq_mhz`) e temperatura (`resource_metrics.avg_temperature_celsius`) como opções do seletor de métrica (junto de tps/ttft/ram/cpu) e ao tipo `Agg`, na tabela "Resumo por modelo × perfil" de `Frontend/src/app/resultados/[id]/page.tsx` — hoje esses dois dados só aparecem no card de cada execução individual (inspetor), nunca agregados por modelo×perfil, embora já venham no payload de `exportar-resultados/` que a tela consome per FR-003 (partial)
