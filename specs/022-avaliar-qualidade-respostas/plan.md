# Implementation Plan: Avaliar Qualidade das Respostas

**Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` (por decisão do usuário — mesmo padrão já usado nas demandas anteriores desta sessão) | **Date**: 2026-08-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/022-avaliar-qualidade-respostas/spec.md`

## Summary

Hoje a "qualidade" de uma resposta é um proxy ingênuo (sobreposição de palavras/Jaccard, `AnalyticsService.analyze_response_quality`) calculado na hora da execução e guardado em `Execution.metrics`. Esta US adiciona um mecanismo de avaliação de qualidade de verdade — um juiz de IA (Gemini, via API REST chamada com `httpx`, já dependência do projeto) que compara a resposta gerada com o gabarito (`expected_response`, já existente desde a 006c) e produz nota + justificativa — disparado **sob demanda**, numa ação separada e explícita (`POST /benchmarks/{id}/avaliar/`), depois que o benchmark já terminou, nunca dentro do caminho cronometrado de inferência (RNF-01). Resultados viram uma nova entidade `ResponseEvaluation` (histórico completo por execução — nunca sobrescreve, FR-008), consultável sem custo novo (`GET /benchmarks/{id}/avaliacoes/`, US2). Por padrão só executa o que ainda não foi avaliado; um parâmetro opcional força reavaliação (FR-012). US-21 (`BenchmarkComparisonService`) e US-19 (`ResultsExportService`), já implementadas nesta sessão, passam a consumir a avaliação real mais recente por execução em vez do proxy ingênuo, que se torna código morto e é removido do caminho de qualidade (mantido apenas onde já é usado por outro motivo — ver research.md, Decisão 6).

## Technical Context

**Language/Version**: Python 3.11+ (mesmo stack de todas as US anteriores do backend)

**Primary Dependencies**: Django REST Framework (endpoints novos no `BenchmarkViewSet` já existente); `httpx` (já dependência do projeto, usado hoje só pro client Ollama/exceções de timeout — reaproveitado aqui pra chamar a API REST do Gemini diretamente, sem adicionar a SDK oficial do Google — Constitution, Princípio VI). Nenhuma dependência nova em `requirements.txt`.

**Storage**: SQLite (dev) — 1 migration nova (`benchmarks.ResponseEvaluation`, FK para `Execution`). Nenhuma mudança de schema em `Execution`/`TextPrompt`.

**Testing**: pytest + pytest-django — testes novos em `Backend/tests/benchmarks/test_quality_judge_service.py` (lógica pura: elegibilidade, skip padrão vs. reavaliação forçada, falha isolada não bloqueia o resto) e `Backend/tests/benchmarks/test_gemini_judge_client.py` (client HTTP, mockado — sem chamada real ao Gemini em nenhum teste automatizado), mais extensão de `test_api.py` (contrato dos dois endpoints novos) e `test_benchmark_comparison_service.py`/`test_results_export_service.py` (US-21/US-19 passam a refletir avaliação real).

**Target Platform**: Backend Django local — única exceção documentada e deliberada ao Princípio I (Localidade Total dos Dados) de todo o projeto: a chamada ao Gemini é externa, sancionada pela própria RNF-06 do backlog ("Nenhum dado é enviado a serviços externos sem ação explícita do usuário, **exceto LLM-as-judge se ativado**") — ver Constitution Check abaixo.

**Project Type**: Web service REST (backend Django) — 2 endpoints novos, reaproveitando o `BenchmarkViewSet` já existente (router já registrado, nenhuma rota manual nova).

**Performance Goals**: N/A explícito para o caminho cronometrado de inferência (a avaliação roda depois, fora dele, FR-001) — sem meta de latência formal para a chamada ao Gemini em si; mesmo precedente já aceito no projeto de que uma ação síncrona pode levar bastante tempo quando envolve N chamadas externas em sequência (a própria action `executar` do benchmark já opera assim, sem fila assíncrona — spec.md, Assumption resolvida por precedente durante o `/speckit-clarify`).

**Constraints**: A chave de acesso ao Gemini vem de variável de ambiente (`GEMINI_API_KEY`, mesmo padrão `os.environ.get` já usado em `config/settings.py`) — sem ela, o endpoint de avaliação recusa com mensagem clara (FR-005), nunca falha silenciosamente. Falha de uma execução individual nunca aborta as demais da mesma solicitação (FR-006).

**Scale/Scope**: Concentrado em `Backend/benchmarks/` — 1 model novo (`ResponseEvaluation`) + 1 migration, 2 serviços novos (`GeminiJudgeClient`, `QualityJudgeService`), 2 `@action` novas em `BenchmarkViewSet`, alterações pontuais em `BenchmarkComparisonService._compare_quality` e `ResultsExportService` (US1/US2/US3 da spec), remoção de `AnalyticsService.aggregate_response_quality` (código morto após esta US, research.md Decisão 6) + testes. Nenhum app novo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS (exceção formal) | Chamada externa ao Gemini — coberta pela exceção de LLM-as-judge emendada na constituição v1.1.0 (2026-08-18), que espelha a RNF-06 do backlog ("...exceto LLM-as-judge se ativado"). As 4 condições da exceção são satisfeitas: ação explícita e separada (FR-001/FR-009), nunca síncrona com a inferência cronometrada, só o texto da resposta + gabarito são enviados (nenhum outro dado do experimento), chave fornecida pelo próprio usuário — ver Complexity Tracking |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Testes novos planejados para os dois serviços (unitário, com o client HTTP mockado) e para o contrato HTTP dos dois endpoints — ver Technical Context/Testing |
| III. Logging Estruturado | ✅ PASS | As duas actions novas logam a solicitação e cada rejeição/falha (por execução, no caso de erro do juiz), mesmo padrão `logger.info`/`logger.warning` já usado em `compare()`/`export_results()` |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS (N/A) | Esta US não roda nenhuma simulação nova — só lê execuções já persistidas e chama um serviço externo de julgamento, fora do caminho de simulação |
| V. Separação Backend/Frontend | ✅ PASS | Dois endpoints REST novos com contrato documentado (`contracts/avaliar-qualidade.md`); nenhuma lógica de apresentação nesta US (spec.md, Assumption: estritamente backend) |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Reaproveita `httpx` (sem SDK nova); reaproveita `expected_response` já existente (sem novo mecanismo de gabarito); remove `aggregate_response_quality` em vez de deixar como código morto paralelo ao novo mecanismo |

**Resultado**: 1 desvio do caso geral do Princípio I, coberto por exceção formal da constituição (v1.1.0, `.specify/memory/constitution.md`, Princípio I §Exceção — LLM-as-judge), não mais uma justificativa informal só dentro deste plano. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/022-avaliar-qualidade-respostas/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── avaliar-qualidade.md
└── tasks.md              ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Backend/
├── config/
│   └── settings.py                          # + GEMINI_API_KEY, GEMINI_MODEL (os.environ.get)
├── benchmarks/
│   ├── models/
│   │   ├── response_evaluation.py            # NOVO — ResponseEvaluation (FK Execution, histórico)
│   │   └── __init__.py                       # + export ResponseEvaluation
│   ├── migrations/
│   │   └── 00XX_responseevaluation.py         # NOVO
│   ├── services/
│   │   ├── gemini_judge_client.py             # NOVO — GeminiJudgeClient.judge(...)
│   │   ├── quality_judge_service.py           # NOVO — QualityJudgeService.evaluate_benchmark(...)
│   │   ├── analytics_service.py               # - aggregate_response_quality (removido, código morto)
│   │   ├── benchmark_comparison_service.py    # _compare_quality passa a usar ResponseEvaluation
│   │   ├── results_export_service.py          # quality_metrics passa a vir de ResponseEvaluation
│   │   └── __init__.py                        # + export GeminiJudgeClient, QualityJudgeService
│   └── views/
│       └── benchmark_viewset.py                # + @action "avaliar" (POST), + @action "avaliacoes" (GET)
└── tests/
    └── benchmarks/
        ├── test_gemini_judge_client.py         # NOVO
        ├── test_quality_judge_service.py       # NOVO
        ├── test_benchmark_comparison_service.py # + testes do bloco quality via ResponseEvaluation
        ├── test_results_export_service.py       # + testes de quality_metrics via ResponseEvaluation
        ├── test_analytics_io.py                 # - testes de aggregate_response_quality (removidos)
        └── test_api.py                          # + contrato dos 2 endpoints novos
```

**Structure Decision**: Tudo dentro do app `benchmarks` já existente — `ResponseEvaluation` é uma entidade sobre `Execution` (mesmo app), e os dois serviços novos seguem o padrão de "um serviço por responsabilidade" já estabelecido (`ConfigurationExporter`, `BenchmarkComparisonService`, `ResultsExportService`). Nenhum app novo — a avaliação de qualidade é conceitualmente mais próxima do domínio central de `benchmarks` (Execution, resultado) do que de `ollama_metrics` (métricas técnicas de latência/recurso).

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|---------------------------------------|
| Princípio I (Localidade Total dos Dados) — chamada externa ao Gemini, coberta pela exceção de LLM-as-judge (constituição v1.1.0) | É o próprio objetivo da US-22 (critério oficial do backlog + RNF-06 que sanciona exatamente esse caso: "...exceto LLM-as-judge se ativado" — agora também formalizado como exceção do Princípio I). Sem chamar um juiz externo, não existe avaliação de qualidade real — a alternativa manual (usuário lendo e julgando cada resposta uma a uma) não escala e não é o que foi pedido | Um "juiz" 100% local (heurística/modelo pequeno rodando via Ollama) foi cogitado na discussão de arquitetura desta sessão e explicitamente descartado pelo usuário em favor de um LLM forte de verdade (Gemini) — a qualidade de um julgamento heurístico não seria confiável o suficiente pra ser a "fonte de verdade" de qualidade que a US-21/US-19 vão passar a exibir |

## Assumptions

- Por decisão explícita do usuário, o trabalho desta US é feito na branch `feature-13b-Separar_Cold_Start_De_Warm_Inference`, já em uso para outras demandas — mesmo padrão de todas as US anteriores desta sessão.
- `benchmark_executor.py` (caminho de execução cronometrada) **não é alterado** por esta US — continua computando e persistindo o proxy ingênuo em `Execution.metrics` como hoje (não é lido por mais ninguém para fins de "qualidade" depois desta US, mas removê-lo do caminho de execução é uma limpeza fora de escopo, não exigida por nenhum FR — evita tocar código sensível a RNF-01 sem necessidade real, Princípio VI).
- O modelo exato do Gemini a usar (`GEMINI_MODEL`) é configurável via variável de ambiente, com um default razoável documentado no research.md — não é uma decisão de produto, é detalhe técnico.
