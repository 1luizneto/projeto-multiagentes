# Implementation Plan: Separar Cold Start de Warm Inference

**Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` | **Date**: 2026-08-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/013b-cold-start-warm-inference/spec.md`

## Summary

Hoje o container restrito de um perfil de hardware é criado uma vez e reaproveitado para todas as células (modelo × prompt × repetição) desse perfil (US-10/US-11b), mas nenhuma repetição é tratada de forma diferente das demais — a primeira chamada de um modelo (que paga o custo de carregá-lo em RAM) é misturada com as chamadas seguintes (já com o modelo residente) nas mesmas estatísticas. Esta US adiciona rastreamento determinístico, dentro de `BenchmarkExecutor._run_profile_cells`, de qual modelo está residente no container em cada momento: a primeira chamada bem-sucedida de um modelo nesse ciclo de vida é marcada `is_cold_start=True` na `Execution`, as seguintes `False`; o `keep_alive` passa a ser gerenciado explicitamente (residência mantida entre repetições, descarregamento explícito ao trocar de modelo — Clarifications, Q2); `AnalyticsService.calculate_statistics` passa a calcular a amostra principal de latência apenas sobre `is_cold_start=False`, sinalizando quando não há amostra warm suficiente (Clarifications, Q1: cold start consome uma das N repetições, sem execução extra). Inclui também, por decisão do usuário, a correção de uma regressão pré-existente no `main` (`BenchmarkConfig.timeout_seconds` declarado dentro de `clean()` em vez de como campo do model), que hoje impede qualquer execução real de benchmark e é pré-requisito para testar esta feature de ponta a ponta.

## Technical Context

**Language/Version**: Python 3.11+ (mesmo stack das US-10/US-11b/US-12)

**Primary Dependencies**: `ollama` 0.6.2 (já instalado) — `Client.generate`/`Client.chat` já suportam o parâmetro `keep_alive: float | str | None` nativamente (confirmado via introspecção da assinatura instalada); nenhuma dependência nova.

**Storage**: SQLite (dev) — 1 migration nova em `benchmarks`: adiciona `Execution.is_cold_start` (`BooleanField(null=True, blank=True)`). Nenhuma migration nova é necessária para a correção do bug de `BenchmarkConfig.timeout_seconds` — a migration `0006_benchmarkconfig_timeout_seconds.py` já registrou esse campo no grafo de migrations do Django; falta apenas declará-lo no `models.py` com a mesma definição, para que `makemigrations` não detecte diferença.

**Testing**: pytest + pytest-django — testes novos/estendidos em `Backend/tests/benchmarks/test_executor.py` (classificação cold/warm, troca de modelo com descarregamento explícito, reclassificação após reinício de container por OOM/timeout, `keep_alive` explícito em toda chamada) e `Backend/tests/benchmarks/test_analytics_service.py` ou equivalente (exclusão de cold start da amostra de latência, sinalização de amostra warm insuficiente). Teste de regressão confirmando que `BenchmarkConfig(timeout_seconds=...)` funciona e que a suíte completa (hoje quebrada no `main`, ver research.md Decisão 5) volta a passar.

**Target Platform**: Backend Django local; mesma dependência de Docker já existente desde US-10/US-11/US-11b/US-12.

**Project Type**: Web service REST (backend Django) — sem endpoint novo; o payload já exposto por `ExecutionSerializer` (consumido pelos endpoints existentes de resultado/detalhe de `BenchmarkViewSet`) ganha uma chave adicional (`is_cold_start`) — mudança aditiva, não quebra contrato. `AnalyticsService.calculate_statistics` (consumida por `generate_results`) ganha chaves adicionais (`cold_start_count`, `warm_sample_size`, `has_sufficient_warm_samples`) e passa a computar `latency_seconds`/`throughput_tps` apenas sobre a subamostra warm — mudança de comportamento no valor de estatísticas já existentes, não na forma do payload.

**Performance Goals**: N/A explícito — o descarregamento explícito de modelo ao trocar (FR-004a) adiciona uma chamada extra ao Ollama por troca de modelo dentro de um perfil (no máximo `nº de modelos - 1` chamadas extras por perfil), custo desprezível frente ao tempo de uma bateria de inferências.

**Constraints**: Cold start é definido por modelo × ciclo de vida do container restrito do perfil (não por modelo × perfil de forma global) — reinício de container (OOM/timeout, US-12) sempre reclassifica a próxima chamada do modelo afetado como cold start (FR-003). Cold start consome uma das N repetições configuradas da célula; o sistema nunca executa uma repetição além de N só para compensar isso (FR-006a, Clarifications Q1).

**Scale/Scope**: Mudança concentrada em 5 arquivos de produção (`execution.py`, `benchmark_config.py`, `ollama_service.py`, `benchmark_executor.py`, `analytics_service.py`) + `execution_serializer.py` + 1 migration + testes. Nenhum app novo, nenhum endpoint novo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa nova; `keep_alive`/descarregamento explícito continuam sendo chamadas ao Ollama já rodando dentro do container restrito local |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Testes novos obrigatórios para classificação cold/warm, troca de modelo, reclassificação por reinício de container, exclusão de cold start das estatísticas, e regressão do bugfix de `timeout_seconds` |
| III. Logging Estruturado | ✅ PASS | Classificação cold/warm passa a constar no `extra` do `logger.info` já existente ("Célula processada"); falha ao descarregar um modelo (best-effort, não deve derrubar o processamento da célula seguinte) gera `logger.warning` estruturado, seguindo o padrão já existente para OOM/timeout |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS | Reforça a fidelidade da simulação — a classificação cold/warm passa a refletir de forma determinística o estado real de residência de memória dentro do container restrito, em vez de tratar todas as repetições como equivalentes |
| V. Separação Backend/Frontend | ✅ PASS | Sem mudança de frontend; `is_cold_start` é uma chave aditiva em `ExecutionSerializer`; `AnalyticsService` muda o *valor* das estatísticas de latência já existentes (agora só sobre warm), mas não a forma do payload consumido |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Nenhuma abstração nova — reaproveita o mecanismo de container-por-perfil já existente (US-10/US-11b) com uma variável de rastreamento simples (`current_loaded_model`) por ciclo de vida do container, no mesmo espírito do `oom_check` já usado para OOM/timeout (US-12); a correção do bug de `timeout_seconds` é a mudança mínima possível (mover a declaração do campo para o lugar certo, sem migration nova) |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/013b-cold-start-warm-inference/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md         ← Phase 1
├── quickstart.md         ← Phase 1
└── tasks.md              ← /speckit-tasks (ainda não criado)
```

Sem `contracts/` nesta US — nenhum endpoint novo; os payloads afetados (`ExecutionSerializer`, `AnalyticsService.calculate_statistics`) já são consumidos pelos endpoints existentes de `BenchmarkViewSet`, e as mudanças são aditivas/de valor, documentadas no `data-model.md` desta feature.

### Source Code (repository root)

```text
Backend/
├── benchmarks/
│   ├── models/
│   │   ├── execution.py                 # + is_cold_start = models.BooleanField(null=True, blank=True)
│   │   └── benchmark_config.py          # BUGFIX (fora do escopo direto do cold/warm, incluído por decisão do
│   │                                     #   usuário): timeout_seconds movido de dentro de clean() para campo de
│   │                                     #   classe, com a MESMA definição já registrada pela migration 0006
│   │                                     #   (PositiveIntegerField, default=120) — makemigrations não deve
│   │                                     #   detectar mudança nenhuma
│   ├── migrations/
│   │   └── 0007_execution_is_cold_start.py   # nova migration (só o novo campo de Execution)
│   ├── serializers/
│   │   └── execution_serializer.py      # Meta.fields (whitelist): + "is_cold_start"
│   └── services/
│       ├── ollama_service.py            # generate_response/multimodal_chat: + parâmetro keep_alive: float | str | None = None,
│       │                                 #   repassado ao client.generate/client.chat;
│       │                                 #   + unload_model(model_name): client.generate(model=model_name, keep_alive=0),
│       │                                 #   sem prompt — chamada best-effort (try/except + logger.warning em falha)
│       ├── benchmark_executor.py        # _run_profile_cells: + variável local current_loaded_model, resetada a
│       │                                 #   None a cada (re)criação do container (mesmo bloco `while remaining`);
│       │                                 #   antes de cada task: is_cold = task["model_name"] != current_loaded_model;
│       │                                 #   se troca de modelo (current_loaded_model is not None e diferente),
│       │                                 #   chama svc.unload_model(current_loaded_model) antes de despachar;
│       │                                 #   chama _process_task(..., is_cold_start=is_cold, keep_alive=-1);
│       │                                 #   se status COMPLETED, current_loaded_model = task["model_name"] e
│       │                                 #   result_data["is_cold_start"] = is_cold (senão, não seta — FR-009)
│       │                                 # _process_task: + parâmetros is_cold_start, keep_alive, repassados a
│       │                                 #   svc.generate_response/multimodal_chat; inclui is_cold_start no
│       │                                 #   result_data apenas quando status vira COMPLETED
│       └── analytics_service.py         # calculate_statistics: successful_runs (COMPLETED) inalterado para
│                                         #   sample_size/successful_executions/success_rate; nova subamostra
│                                         #   warm_runs = [r in successful_runs if is_cold_start is False];
│                                         #   latency_seconds/throughput_tps passam a ser calculados sobre warm_runs;
│                                         #   + cold_start_count, warm_sample_size, has_sufficient_warm_samples
│
Backend/tests/
└── benchmarks/
    ├── test_executor.py                 # + testes de classificação cold/warm, troca de modelo com descarregamento
    │                                     #   explícito, reclassificação após reinício de container (OOM/timeout),
    │                                     #   keep_alive explícito em toda chamada, regressão do bugfix de
    │                                     #   timeout_seconds (suíte completa volta a passar)
    ├── test_analytics_io.py             # TestAnalyticsService (já existe) — exclusão de cold start da amostra de
    │                                     #   latência, sinalização de amostra warm insuficiente
    ├── test_core_services.py            # TestOllamaService (já existe) — keep_alive repassado em generate_response/
    │                                     #   multimodal_chat, novo método unload_model
    └── test_execution_serializer.py     # (já existe) — is_cold_start exposto pelo ExecutionSerializer
```

**Structure Decision**: Todo o trabalho fica dentro do app `benchmarks` já existente, reaproveitando `BenchmarkExecutor`, `OllamaService`, `AnalyticsService` e o modelo `Execution`. Nenhum app novo, nenhuma entidade nova além do campo `is_cold_start`. A correção do bug pré-existente em `BenchmarkConfig` é escopo mínimo (mover a declaração de um campo, sem migration nova) e está confinada ao mesmo arquivo já listado nesta feature.

## Complexity Tracking

> Sem violações na Constitution Check — seção não aplicável.
